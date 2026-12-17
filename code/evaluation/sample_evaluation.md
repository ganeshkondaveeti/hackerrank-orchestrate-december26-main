# Evaluation: sample

Mode: sample · Output: agent traces · Requests: sample_marketing_requests.csv

## Summary

| Verdict | Cases |
| --- | --- |
| PASS | 10 |
| WARN | 2 |
| FAIL | 0 |

Cases matching the baseline exactly: 100%.

### Most frequent findings

| Code | Severity | Cases | Example cases |
| --- | --- | --- | --- |
| EV-T03 | INFO | 12 | case_03, case_04, case_08, case_11, case_14 |
| EV-R10 | WARN | 2 | case_20, case_27 |
| EV-T05 | INFO | 1 | case_27 |

### By check group

| Group | PASS | WARN | FAIL |
| --- | --- | --- | --- |
| evidence | 12 | 0 | 0 |
| reasoning | 10 | 2 | 0 |
| decision | 12 | 0 | 0 |
| contract | 12 | 0 | 0 |
| trace | 12 | 0 | 0 |

### By objective

| Objective | Cases | PASS | WARN | FAIL |
| --- | --- | --- | --- | --- |
| cost_per_outcome | 10 | 9 | 1 | 0 |
| max_confirmed_outcomes | 1 | 1 | 0 | 0 |
| net_value | 1 | 0 | 1 | 0 |

---

## case_03 — PASS

Objective: max_confirmed_outcomes · Budget: $185 · Allocated: $73 · Unallocated: $112

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_04 — PASS

Objective: cost_per_outcome · Budget: $165 · Allocated: $81 · Unallocated: $84

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_08 — PASS

Objective: cost_per_outcome · Budget: $131 · Allocated: $82 · Unallocated: $49

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_11 — PASS

Objective: cost_per_outcome · Budget: $200 · Allocated: $144 · Unallocated: $56

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_14 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $157 · Unallocated: $3

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_19 — PASS

Objective: cost_per_outcome · Budget: $182 · Allocated: $81 · Unallocated: $101

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_20 — WARN

Objective: cost_per_outcome · Budget: $191 · Allocated: $168 · Unallocated: $23

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [54.05] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_21 — PASS

Objective: cost_per_outcome · Budget: $154 · Allocated: $154 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_23 — PASS

Objective: cost_per_outcome · Budget: $137 · Allocated: $77 · Unallocated: $60

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_27 — WARN

Objective: net_value · Budget: $197 · Allocated: $170 · Unallocated: $27

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [578.0, 494.0] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_31 — PASS

Objective: cost_per_outcome · Budget: $151 · Allocated: $151 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## case_35 — PASS

Objective: cost_per_outcome · Budget: $70 · Allocated: $50 · Unallocated: $20

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Baseline:** same pairs; amounts equal.

## No agent row

These sample cases have no final_row in the trace, so they were not scored.

