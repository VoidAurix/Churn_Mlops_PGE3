# Lab 1.3 - A test suite that finds bugs

## My results (verified 2026-12-18)
| Step | Output |
|---|---|
| 1. ruff + empty pytest | `All checks passed!`; pytest exit code 5 (no tests) |
| 2. data tests | `tests/conftest.py` (session fixtures `customers`, `model`, `model_file`) + `tests/test_data.py` |
| 3. ruff, pre-commit | `make lint` clean, hooks installed (`.pre-commit-config.yaml`) |
| 4. Hypothesis | `tests/test_properties.py`: 1 property runs, 2 skipped (`needs churn.api`, `needs churn.monitoring`) |
| Full suite | `28 passed, 2 skipped` |
| 5. Coverage | `pytest --cov=churn`: TOTAL 77 %; `train.py` 0 %, `prepare.py` 57 %, `data.py` 74 %, `schema.py` and `config.py` 100 % |

## Exercises
- **Comment out `drop_duplicates`:** 4 tests fail (`test_cleaned_data_respects_the_contract`, `test_clean_removes_duplicate_customers`, plus `test_schema_rejects_inconsistent_total_charges` and `test_split_is_stratified`, which also rely on clean data; the page names the first 2). Line restored.
- **Unexpected column:** added `test_schema_rejects_an_unexpected_column` (`discount` column). pandera raises `SchemaErrors` (plural) for a schema-level failure, so the test accepts both error types and checks the message.
- **Remove `.clip(lower=1)`:** Hypothesis reports a falsifying example with `tenure_months: 0` (division by zero). The example tests did not catch it because none of them uses tenure 0 with this ratio. Line restored.
- **Why CLI modules can stay untested by unit tests:** `train.py` only wires calls together and is run by the pipeline/CI anyway. Test the decision logic first: the quality gate (`evaluate.py`) and the promotion rule (`registry.py`).

## Review questions
1. **Exit code 5:** pytest found no tests. CI must not treat "nothing tested" as success, so the job fails.
2. **Session-scoped fixtures:** generating 3,000 customers and training a model once makes the suite fast. Keep a fixture function-scoped when tests modify it.
3. **Hypothesis vs example tests:** it searches many inputs and shrinks the failure to the simplest one (tenure 0), an edge case nobody thought of.
4. **0 % modules:** `train.py` here (CLI). I would test the gate and the promotion rule first.
