# Lab 3.4 checkpoint

- [x] **You know the request rate at which one container saturates, and what happens to p95 beyond it.**
  `uvx locust -f loadtest/locustfile.py --host http://localhost:8000 --headless --users N --spawn-rate 20 --run-time 20s` against the production image (`churn-api:local`, champion v2), N = 10 → 200:
  ```
  Users  req/s  p50   p95   p99  (ms)
     20   54.6   65   110   230
     40   88.3  140   310   480   ← knee
     80   88.9  590   810   980
    200   86.7 2000  2400  2600
  docker stats (80 users): churn-api 105.19% CPU, 174.4MiB
  ```
  One container saturates at **~88–90 req/s from ~40 users**. Beyond it throughput stays flat and p95 explodes (310 ms → 2.4 s): requests queue in front of one uvicorn process that is bound to one core by the GIL. Little's law: 200 / 86.7 − 0.3 = 2.0 s ≈ measured average 1.93 s.

- [x] **The load test is committed.**
  ```
  git log --oneline -- loadtest/locustfile.py
  47dcced Add a Locust load test of the prediction API
  ```

- [x] **Advanced: `kubectl rollout status deployment/churn-api` succeeds; a rollout and a rollback complete without failed requests.**
  ```
  kubectl rollout status deployment/churn-api --timeout=180s
  deployment "churn-api" successfully rolled out
  # rollout local → v3 under load (load pod, 240 s, 12 threads)
  requests ok=30415 failed=0 by model version={'2': 2406, '744563d55d1843988221f8fe69a8bb25': 28009}
  # rollback v3 → local under load
  requests ok=38968 failed=0 by model version={'744563d55d1843988221f8fe69a8bb25': 2314, '2': 36654}
  kubectl run check ... urlopen('http://churn-api/model')  →  {"version":2,"model_name":"churn-classifier","alias":"champion",...}
  ```
  Met **after a fix**. The page's manifests gave `failed=107` (0.38%) on the first rollout: *Connection refused* in two ~1 s bursts, one per old pod. The cause is the race between SIGTERM and kube-proxy removing the endpoint. Adding `lifecycle.preStop.sleep: {seconds: 5}` to `k8s/deployment.yaml` brought it to 0 for both the rollout and the rollback (details in ANSWERS.md, Step 4).

- [x] **Advanced: the HPA adds replicas under load and removes them afterwards.**
  ```
  kubectl get hpa churn-api   (sampled every 15 s)
  +15s   cpu: 1%/70%     replicas 2
  +46s   cpu: 341%/70%   replicas 4
  +61s   cpu: 237%/70%   replicas 6
  +470s  cpu: 1%/70%     replicas 6   (load over)
  +777s  cpu: 1%/70%     replicas 2
  kubectl describe hpa churn-api
    SuccessfulRescale  New size: 4; reason: cpu resource utilization (percentage of request) above target
    SuccessfulRescale  New size: 6; reason: cpu resource utilization (percentage of request) above target
    SuccessfulRescale  New size: 2; reason: All metrics below target
  load pod: requests ok=32816 failed=0
  ```

## Commits and clean-up
```
git log --oneline dbb172e..HEAD
d4a09a6 Deploy the API on Kubernetes with probes, rolling updates and an HPA
47dcced Add a Locust load test of the prediction API
kind delete cluster --name churn   → Deleted nodes: ["churn-control-plane"]
kind get clusters                  → No kind clusters found.
```
