# Lab 1.2 - Validate, quarantine, fail fast

## My results (verified 2026-11-28)
| Step | Output |
|---|---|
| 1. Contract on the real export | `contract OK: 5000 rows, 10 columns checked` |
| 2. prepare on valid data | `prepare: 5025 raw rows, train 4000, test 1000` |
| 2. prepare on broken data (`contract="weekly"` row 3, `tenure_months=-2` row 10) | stops with `SchemaErrors`: `in_range(0, 72)`, `isin([...])`, `total_charges_consistent` |
| 2. after `make data` | passes again, same metrics (ROC AUC 0.8428) |
| 3. Quarantine of the corrupted week | `997 valid, 3 quarantined`, each with a reason (contract, tenure, monthly_charges) |
| 4. Batch checks | `only 10 rows (minimum 100): incomplete export?` and `columns too empty: {'support_calls': 1.0}` |
| 5. Failure report | `in_range(0, 500)` 5 rows, `in_range(0, 72)` 1, `isin` 1, `total_charges_consistent` 1; rows `[3, 10, 20, 21, 22, 23, 24]` |

## Questions
- **Why does tenure -2 give two errors?** It breaks the range rule and the cross-column rule (total cannot exceed tenure x price). That is fine: the report lists every rule a row breaks.
- **Why are batch problems not quarantined?** They describe the file (too few rows, empty column), not single rows.
- **Why does a missing column raise instead of quarantining?** It is a table-level failure with no row index, so no single row can be set aside.
- **When to do what:** training fails fast (never train on bad data); scoring quarantines bad rows with a reason and scores the rest; a broken file is rejected whole.
- **Rule:** never hand-edit the raw CSV; fix the producer or document a cleaning rule.
- **Note:** count distinct row indexes, because a row-level check produces one failure per column.
