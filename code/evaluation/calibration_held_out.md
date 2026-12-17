# Sample calibration

Split: held_out. IDs taken from split.json.

Compared: 12. No agent row: 0.

## Totals

| Metric | Actual | Held-out target |
| --- | --- | --- |
| Rows with no contract FAIL | 100.0% | 100% |
| Deterministic FAIL cases | 0 | 0 |
| Allocation pair F1 | 1.000 | ≥ 0.85 |
| Amount MAE (USD) | 0.000 | reported |
| Exact amount rate | 100.0% | reported |
| Unallocated within $5 | 100.0% | ≥ 85% |
| Metric value agreement | 100.0% | ≥ 95% |
| Status agreement | 100.0% | ≥ 95% |
| Metric coverage Jaccard | 1.000 | ≥ 0.95 |
| Evidence ID recall | 0.948 | ≥ 0.7 |
| Evidence ID precision | 0.907 | reported |
| Analyzed comparison recall | n/a | 100% |
| Proposed test presence | n/a | reported |
| Feasibility agreement | n/a | reported |
| Creative overlap | n/a | reported |
| Mean judge score | not run | ≥ 4.0 / 5 |

Targets apply to the held-out split. This file reports the cases that have an agent row.

## Not run

None.

## Per case

| Case | Pair F1 | Amount MAE | Unallocated Δ | Value agreement | Evidence recall |
| --- | --- | --- | --- | --- | --- |
| case_03 | 1.000 | 0.000 | 0.000 | 100.0% | 0.920 |
| case_04 | 1.000 | 0.000 | 0.000 | 100.0% | 0.960 |
| case_08 | 1.000 | 0.000 | 0.000 | 100.0% | 0.958 |
| case_11 | 1.000 | 0.000 | 0.000 | 100.0% | 0.955 |
| case_14 | 1.000 | 0.000 | 0.000 | 100.0% | 0.962 |
| case_19 | 1.000 | 0.000 | 0.000 | 100.0% | 0.952 |
| case_20 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_21 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_23 | 1.000 | 0.000 | 0.000 | 100.0% | 0.920 |
| case_27 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_31 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_35 | 1.000 | 0.000 | 0.000 | 100.0% | 0.750 |

## Largest differences

- case_03: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
- case_04: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
- case_08: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
- case_11: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
- case_14: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
