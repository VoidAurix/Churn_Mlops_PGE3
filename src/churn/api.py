"""Churn prediction API: serves the champion model over HTTP.

uvicorn churn.api:app --reload                                         # development
MODEL_PATH=models/champion/model.joblib uvicorn churn.api:app --port 8000

Endpoints:
- GET  /health   liveness, never calls the model
- GET  /model    version and metadata of the model being served
- POST /predict  churn probabilities for 1 to 1 000 customers
- GET  /metrics  Prometheus metrics

Environment variables:
- MODEL_PATH         model file (default models/model.joblib)
- PREDICTION_LOG     JSON Lines file where every prediction is appended (optional)
- SHADOW_MODEL_PATH  second model scored on the same requests, never returned (optional)
- CHURN_API_KEY      when set, /predict requires the X-API-Key header

Every response carries an X-Request-ID header (taken from the request or created),
and every request writes one JSON line to the "churn.access" logger.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Request, Response, Security
from fastapi.security import APIKeyHeader
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from pydantic import BaseModel, ConfigDict, Field

from churn.features import FEATURES

logger = logging.getLogger("churn.api")
access_logger = logging.getLogger("churn.access")
if not access_logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    access_logger.addHandler(_handler)
    access_logger.setLevel(logging.INFO)
    access_logger.propagate = False


class Customer(BaseModel):
    """One customer, as the CRM sends it. Unknown fields are refused (typos fail loudly)."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "customer_id": "C042-000123",
                    "tenure_months": 5,
                    "monthly_charges": 89.9,
                    "total_charges": 449.5,
                    "contract": "month-to-month",
                    "payment_method": "electronic-check",
                    "internet_service": "fiber",
                    "support_calls": 4,
                    "is_senior": 0,
                }
            ]
        },
    )

    customer_id: str | None = None  # echoed back, never used by the model
    tenure_months: int = Field(ge=0, le=72)
    monthly_charges: float = Field(gt=0, le=500)
    total_charges: float | None = Field(default=None, ge=0)
    contract: Literal["month-to-month", "one-year", "two-year"]
    payment_method: Literal["card", "bank-transfer", "electronic-check"]
    internet_service: Literal["fiber", "dsl", "none"]
    support_calls: int = Field(ge=0, le=100)
    is_senior: Literal[0, 1]


class PredictRequest(BaseModel):
    customers: list[Customer] = Field(min_length=1, max_length=1000)


class Prediction(BaseModel):
    customer_id: str | None
    churn_probability: float
    churn: bool


class PredictResponse(BaseModel):
    model_version: str
    predictions: list[Prediction]


class Metrics:
    """Prometheus metrics, in their own registry so each app (and test) starts at zero."""

    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        r = self.registry
        self.requests = Counter(
            "churn_api_requests_total", "HTTP requests", ["endpoint", "status"], registry=r
        )
        self.latency = Histogram(
            "churn_api_request_latency_seconds", "Request latency", ["endpoint"], registry=r
        )
        self.predictions = Counter(
            "churn_predictions_total", "Predictions by class", ["label"], registry=r
        )
        for label in ("churn", "stay"):
            self.predictions.labels(label)
        self.probability = Histogram(
            "churn_prediction_probability",
            "Predicted churn probability",
            buckets=[i / 10 for i in range(1, 11)],
            registry=r,
        )
        self.monthly_charges = Histogram(
            "churn_input_monthly_charges",
            "monthly_charges received (input drift)",
            buckets=[20, 40, 60, 80, 100, 120, 140],
            registry=r,
        )
        self.model_info = Gauge(
            "churn_model_info", "Model currently served", ["version"], registry=r
        )
        self.shadow_disagreements = Counter(
            "churn_shadow_disagreements_total",
            "Customers for which the shadow model takes the other decision",
            registry=r,
        )
        self.shadow_abs_diff = Histogram(
            "churn_shadow_abs_diff",
            "Absolute difference between shadow and served probabilities",
            buckets=[0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0],
            registry=r,
        )
        self.shadow_errors = Counter(
            "churn_shadow_errors_total", "Shadow model failures", registry=r
        )


def create_app(
    model_path: str | Path | None = None,
    prediction_log: str | Path | None = None,
    threshold: float = 0.5,
    shadow_model_path: str | Path | None = None,
    api_key: str | None = None,
) -> FastAPI:
    """Build the API. Arguments win over environment variables (tests use arguments)."""
    model_path = Path(model_path or os.environ.get("MODEL_PATH", "models/model.joblib"))
    log_path = prediction_log or os.environ.get("PREDICTION_LOG")
    shadow_path = shadow_model_path or os.environ.get("SHADOW_MODEL_PATH")
    expected_key = api_key or os.environ.get("CHURN_API_KEY")
    key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

    def require_api_key(key: str | None = Security(key_header)) -> None:
        # compare_digest takes the same time for every wrong key (no timing attack)
        if expected_key and not (key and secrets.compare_digest(key, expected_key)):
            raise HTTPException(status_code=401, detail="invalid or missing API key")

    metrics = Metrics()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Loaded once, at start-up: never per request.
        app.state.model = joblib.load(model_path)
        meta_file = model_path.with_name("metadata.json")
        app.state.metadata = json.loads(meta_file.read_text()) if meta_file.exists() else {}
        app.state.version = str(
            app.state.metadata.get("version") or app.state.metadata.get("run_id", "unknown")
        )
        metrics.model_info.labels(version=app.state.version).set(1)
        app.state.shadow = joblib.load(shadow_path) if shadow_path else None
        yield

    app = FastAPI(title="Churn prediction API", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def observe(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        response.headers["X-Request-ID"] = request_id
        endpoint = request.url.path
        if endpoint != "/metrics":
            metrics.latency.labels(endpoint).observe(elapsed)
            metrics.requests.labels(endpoint, str(response.status_code)).inc()
            access_logger.info(
                json.dumps(
                    {
                        "request_id": request_id,
                        "method": request.method,
                        "path": endpoint,
                        "status": response.status_code,
                        "duration_ms": round(elapsed * 1000, 1),
                    }
                )
            )
        return response

    def _shadow_scores(shadow_model, X: pd.DataFrame, proba):
        """Score the shadow model; any failure is counted, never sent to the caller."""
        if shadow_model is None:
            return None
        try:
            shadow = shadow_model.predict_proba(X)[:, 1]
        except Exception:
            metrics.shadow_errors.inc()
            logger.exception("shadow model failed")
            return None
        for p_served, p_shadow in zip(proba, shadow, strict=True):
            metrics.shadow_abs_diff.observe(abs(float(p_shadow) - float(p_served)))
            if (p_shadow >= threshold) != (p_served >= threshold):
                metrics.shadow_disagreements.inc()
        return shadow

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/model")
    def model_info(request: Request) -> dict:
        return {"version": request.app.state.version, **request.app.state.metadata}

    # def, not async def: inference is CPU-bound, FastAPI runs it in a thread pool.
    @app.post("/predict", response_model=PredictResponse, dependencies=[Depends(require_api_key)])
    def predict(payload: PredictRequest, request: Request) -> PredictResponse:
        rows = [c.model_dump() for c in payload.customers]
        X = pd.DataFrame(rows)[FEATURES]
        try:
            proba = request.app.state.model.predict_proba(X)[:, 1]
        except Exception as exc:
            logger.exception("model inference failed")
            raise HTTPException(status_code=500, detail="model inference failed") from exc

        predictions = []
        for row, p in zip(rows, proba, strict=True):
            label = bool(p >= threshold)
            metrics.predictions.labels("churn" if label else "stay").inc()
            metrics.probability.observe(float(p))
            metrics.monthly_charges.observe(row["monthly_charges"])
            predictions.append(
                Prediction(
                    customer_id=row["customer_id"],
                    churn_probability=round(float(p), 4),
                    churn=label,
                )
            )
        shadow = _shadow_scores(request.app.state.shadow, X, proba)
        if log_path:
            _append_log(Path(log_path), rows, proba, request.app.state.version, shadow)
        return PredictResponse(model_version=request.app.state.version, predictions=predictions)

    @app.get("/metrics")
    def prometheus_metrics() -> Response:
        return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    return app


def _append_log(path: Path, rows: list[dict], proba, version: str, shadow=None) -> None:
    """Append one JSON line per prediction (read by monitoring on Day 4)."""
    timestamp = datetime.now(UTC).isoformat(timespec="seconds")
    lines = []
    for i, (row, p) in enumerate(zip(rows, proba, strict=True)):
        record = {
            "timestamp": timestamp,
            "model_version": version,
            **row,
            "churn_probability": round(float(p), 4),
        }
        if shadow is not None:
            record["shadow_probability"] = round(float(shadow[i]), 4)
        lines.append(json.dumps(record))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except OSError as exc:
        # Logging must never break a prediction.
        logger.warning("cannot write prediction log %s: %s", path, exc)


app = create_app()
