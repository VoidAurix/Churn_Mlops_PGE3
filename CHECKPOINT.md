# Lab 4.2 checkpoint

- [x] **`uv run pytest tests/test_monitoring.py` passes.**
  ```
  ........                                                                 [100%]
  8 passed in 4.36s
  (whole suite: 59 passed, 1 warning in 13.88s)
  ```

- [x] **Three reports exist: `reports/drift-week7.json`, `reports/drift-week8.json` and `reports/drift-week9.json`.**
  ```
  drift-log.json     1472
  drift-week7.json   1874
  drift-week8.json   1912
  drift-week9.json   2139
  ```
  (git-ignored, like the page says; regenerate with the commands in ANSWERS.md.)

- [x] **The report flags the drifted week (PSI, ROC AUC 0.796) and not the normal week.**
  ```
  week 7: dataset drift: False (0% of features)   roc_auc 0.8458 degraded: False  -> no action needed
  week 8: monthly_charges 0.372 YES, support_calls 0.433 YES
          dataset drift: True (29% of features)   roc_auc 0.796  degraded: True   -> retrain the model
  ```

- [x] **You can explain why the `--drift 0.6` week degrades before most features cross the PSI threshold.**
  Week 9: only `monthly_charges` is flagged (PSI 0.230, 14 % of features: no dataset drift), but the ROC AUC is already 0.7699. The drift is mostly concept drift, plus small shifts spread over several features: the link between inputs and churn changed (support calls no longer mean churn, price matters more) before any single input moved past 0.2. PSI looks at one feature at a time and at inputs only. The domain classifier, which combines the features, flags it (AUC 0.689 > 0.6), and the labels confirm the drop. Monitor the inputs and the performance, and get the labels early.

- [x] **Advanced: Step 4 (domain classifier) and Step 5 (estimated performance).**
  ```
  week 8: domain classifier AUC 0.8205 (drift)   week 7: 0.4834 (no drift)   week 9: 0.6889 (drift)
  estimated precision week 7: 0.659 (real 0.661)   week 8: 0.731 (real 0.485)
  ```
