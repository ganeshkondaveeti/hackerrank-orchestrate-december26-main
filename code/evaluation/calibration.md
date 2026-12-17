# Sample calibration

Split: tuning. IDs taken from split.json.

Compared: 25. No agent row: 0.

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
| Evidence ID recall | 0.965 | ≥ 0.7 |
| Evidence ID precision | 0.853 | reported |
| Analyzed comparison recall | 100.0% | 100% |
| Proposed test presence | 100.0% | reported |
| Feasibility agreement | 100.0% | reported |
| Creative overlap | 85.7% | reported |
| Mean judge score | not run | ≥ 4.0 / 5 |

Targets apply to the held-out split. This file reports the cases that have an agent row.

## Not run

None.

## Per case

| Case | Pair F1 | Amount MAE | Unallocated Δ | Value agreement | Evidence recall |
| --- | --- | --- | --- | --- | --- |
| case_01 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_02 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_05 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_06 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_07 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_09 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_10 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_12 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_13 | 1.000 | n/a | 0.000 | 100.0% | 0.905 |
| case_15 | 1.000 | 0.000 | 0.000 | 100.0% | 0.952 |
| case_16 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_17 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_18 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_22 | 1.000 | 0.000 | 0.000 | 100.0% | 0.957 |
| case_24 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_25 | 1.000 | 0.000 | 0.000 | 100.0% | 0.950 |
| case_26 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_28 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_29 | 1.000 | 0.000 | 0.000 | 100.0% | 0.952 |
| case_30 | 1.000 | 0.000 | 0.000 | 100.0% | 0.957 |
| case_32 | 1.000 | 0.000 | 0.000 | 100.0% | 0.909 |
| case_33 | 1.000 | 0.000 | 0.000 | 100.0% | 1.000 |
| case_34 | 1.000 | n/a | 0.000 | 100.0% | 0.750 |
| case_636 | 1.000 | 0.000 | 0.000 | 100.0% | 0.900 |
| case_637 | 1.000 | 0.000 | 0.000 | 100.0% | 0.900 |

## Largest differences

- case_01: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
- case_02: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
- case_05: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
- case_06: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
- case_07: pair F1 1.000, amount MAE 0.000, unallocated Δ 0.000. 
