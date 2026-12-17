# Evaluator meta-eval

Deterministic suite: PASS.

## Gold rows

Deterministic FAIL: 0. Deterministic PASS: 36. Judge WARN verdicts: 1.

Expected: no deterministic FAIL, and at most 3 judge WARN verdicts when the judge runs.

## Mutations

| ID | Expected | Actual | Codes | OK |
| --- | --- | --- | --- | --- |
| M01 | FAIL EV-D03 | FAIL | EV-E07, EV-D04, EV-D03, EV-D03 | yes |
| M02 | FAIL EV-D01 | FAIL | EV-E06, EV-D01, EV-D12 | yes |
| M03 | FAIL EV-D02 | FAIL | EV-D02, EV-D08, EV-D12 | yes |
| M04 | FAIL EV-D04 | FAIL | EV-E07, EV-D04, EV-D05, EV-D03, EV-D03, EV-D03 | yes |
| M05 | FAIL EV-D05 | FAIL | EV-D05 | yes |
| M06 | FAIL EV-D06 | FAIL | EV-D06, EV-D03 | yes |
| M07 | FAIL EV-D07 | FAIL | EV-E07, EV-E07, EV-D04, EV-D07, EV-D03 | yes |
| M08 | FAIL EV-D09 | FAIL | EV-E06, EV-D03, EV-D09 | yes |
| M09 | FAIL EV-R02 | FAIL | EV-R02 | yes |
| M10 | FAIL EV-R02 | FAIL | EV-R02 | yes |
| M11 | FAIL EV-R01 | FAIL | EV-R01 | yes |
| M12 | FAIL EV-R03 | FAIL | EV-R02, EV-R02, EV-R03 | yes |
| M13 | FAIL EV-E04 | FAIL | EV-E04, EV-R05, EV-D12, EV-D14 | yes |
| M14 | FAIL EV-E02 | FAIL | EV-E02 | yes |
| M15 | FAIL EV-E03 | FAIL | EV-E03 | yes |
| M16 | FAIL EV-R09 | FAIL | EV-R09 | yes |
| M17 | FAIL EV-R09 | FAIL | EV-R09 | yes |
| M18 | FAIL EV-D03 | FAIL | EV-E06, EV-E07, EV-R05, EV-D03, EV-D12 | yes |
| M19 | FAIL EV-R07 | FAIL | EV-R07 | yes |
| M20 | WARN EV-E08 | WARN | EV-E08 | yes |
| M21 | WARN EV-T06 | WARN | EV-T06, EV-T09 | yes |
| M22 | WARN EV-R11 | WARN | EV-R11 | yes |
| M24 | WARN EV-R05 | WARN | EV-R05 | yes |
| M25 | WARN EV-D12 | WARN | EV-D12 | yes |
| M28 | FAIL EV-D03 | FAIL | EV-E07, EV-E07, EV-D03, EV-D09, EV-D12 | yes |
| M29 | FAIL EV-D11 | FAIL | EV-D11, EV-D12, EV-T09 | yes |
| M26 | FAIL EV-C01 | FAIL | EV-C01 | yes |
| M27 | FAIL EV-C11 | FAIL | EV-C11 | yes |
| M23 | WARN judge faithfulness | WARN | judge faithfulness | yes |

## Seeded bugs

- Snapshot (earliest instead of latest): PASS (81 of 81 affected cases flagged)
- Current limit (latest reported_on, ignoring effective_on): PASS (51 of 51 next-release cases flagged)

## Trace flags

- No trace: PASS
- Fallback row: PASS
- Safety-net row: PASS

## Judge

Gold judge WARN verdicts: 1 (limit 3), judge errors 0. PASS. Stability 18/20 within 1 point: PASS. M23 judge WARN on 3/3: PASS.  M21 repeats: PASS 3/3 via EV-T06.
