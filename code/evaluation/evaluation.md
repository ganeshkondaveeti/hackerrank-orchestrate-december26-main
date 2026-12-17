# Evaluation: scored

Mode: scored · Output: output.csv · Requests: marketing_requests.csv

## Summary

| Verdict | Cases |
| --- | --- |
| PASS | 361 |
| WARN | 139 |
| FAIL | 0 |

Cases matching the baseline exactly: 88%.

### Most frequent findings

| Code | Severity | Cases | Example cases |
| --- | --- | --- | --- |
| EV-T03 | INFO | 500 | case_100, case_101, case_102, case_103, case_106 |
| EV-D12 | WARN | 55 | case_103, case_127, case_150, case_156, case_164 |
| EV-R07 | WARN | 36 | case_107, case_126, case_128, case_184, case_192 |
| EV-R10 | WARN | 35 | case_106, case_122, case_131, case_145, case_160 |
| EV-T05 | INFO | 24 | case_102, case_151, case_169, case_170, case_246 |
| EV-E10 | INFO | 20 | case_106, case_131, case_160, case_170, case_176 |
| EV-T06 | WARN | 10 | case_210, case_232, case_235, case_260, case_263 |
| EV-C12 | WARN | 6 | case_138, case_426, case_433, case_459, case_50 |
| EV-D14 | WARN | 5 | case_382, case_513, case_595, case_639, case_75 |
| EV-R09 | WARN | 1 | case_459 |

### By check group

| Group | PASS | WARN | FAIL |
| --- | --- | --- | --- |
| evidence | 500 | 0 | 0 |
| reasoning | 430 | 70 | 0 |
| decision | 445 | 55 | 0 |
| contract | 494 | 6 | 0 |
| trace | 490 | 10 | 0 |

### By objective

| Objective | Cases | PASS | WARN | FAIL |
| --- | --- | --- | --- | --- |
| cost_per_outcome | 418 | 308 | 110 | 0 |
| max_confirmed_outcomes | 30 | 14 | 16 | 0 |
| net_value | 52 | 39 | 13 | 0 |

---

## case_100 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed isolated test are well supported; one creative detail is unconfirmed.
**Baseline:** same pairs; amounts equal.

## case_101 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and supports the allocation with current performance and placement constraints.
**Baseline:** only agent ['ad_102/scope_1113']; only baseline ['ad_101/scope_1113']; amount delta {}; unallocated delta 0.0.

## case_102 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $130 allocation is supported by the confirmed results and available scope capacity.
**Baseline:** same pairs; amounts equal.

## case_103 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $108 · Unallocated: $22

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_54/scope_1115 has $22 of room while $22 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan answers the follow-up slot question and appropriately leaves $22 unallocated.
**Baseline:** only agent ['ad_55/scope_1115']; only baseline ['ad_54/scope_1115']; amount delta {}; unallocated delta 22.0.

## case_106 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [3.4] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the allocation and treats the peer CTR as a directional engagement benchmark, not a sales target.
**Baseline:** same pairs; amounts equal.

## case_107 — WARN

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_107 finding has numbers [8.74, 1.82, 8.0, 9.52] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the challenger booking while appropriately limiting the causal and replication claims.
**Baseline:** same pairs; amounts equal.

## case_109 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $67 · Unallocated: $68

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and supports both the immediate commitment and the conditional test recommendation.
**Baseline:** same pairs; amounts equal.

## case_111 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and respects the secondary limit.
**Baseline:** same pairs; amounts equal.

## case_112 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the combined treatment without attributing its improvement to either edit alone.
**Baseline:** same pairs; amounts equal.

## case_113 — PASS

Objective: cost_per_outcome · Budget: $174 · Allocated: $109 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan answers the rollout and test questions using the mature evidence and available balance.
**Baseline:** same pairs; amounts equal.

## case_114 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the best eligible option.
**Baseline:** same pairs; amounts equal.

## case_115 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $125 allocation matches the baseline and is supported by the confirmed outcomes and current local approval.
**Baseline:** same pairs; amounts equal.

## case_116 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $150 allocation matches the eligible, limit-compliant cost-per-outcome objective.
**Baseline:** same pairs; amounts equal.

## case_117 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and answers both asks.
**Baseline:** same pairs; amounts equal.

## case_118 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $77 · Unallocated: $78

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $77 and leaves $78 unallocated for supported reasons.
**Baseline:** same pairs; amounts equal.

## case_119 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $65 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 4. The allocation and proposed test are supported, but the rationale incorrectly describes ad_54 as not fundable.
**Baseline:** same pairs; amounts equal.

## case_121 — PASS

Objective: cost_per_outcome · Budget: $184 · Allocated: $122 · Unallocated: $62

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the supported rollout and proposes an affordable, focused test without treating the booking deadline as a test-result deadline.
**Baseline:** same pairs; amounts equal.

## case_122 — WARN

Objective: cost_per_outcome · Budget: $176 · Allocated: $139 · Unallocated: $37

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [18.0] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The proposed test is appropriate but cannot be funded at the stated minimum from the remaining budget.
**Baseline:** same pairs; amounts equal.

## case_123 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan distinguishes the observed package improvement from an unproven single-edit effect and proposes a suitable isolation test.
**Baseline:** same pairs; amounts equal.

## case_124 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $72 · Unallocated: $73

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and supports the conditional follow-up test with the settled cohort result.
**Baseline:** same pairs; amounts equal.

## case_126 — WARN

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_126 finding has numbers [3.0, 2.32] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and follow-up test fit the brief. Two supporting details cannot be independently confirmed from the supplied packet.
**Baseline:** same pairs; amounts equal.

## case_127 — WARN

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_197/scope_1122 is ahead of funded ad_196/scope_1122
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 4 · objective_fit 5. The reservation and follow-up test are well supported; the account-term reconciliation could be more explicit.
**Baseline:** only agent ['ad_196/scope_1122']; only baseline ['ad_197/scope_1122']; amount delta {}; unallocated delta 0.0.

## case_128 — WARN

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_128 finding has numbers [8.95, 5.29] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The hold decision is supported: the edited arm's late-rate report settles after the booking deadline.
**Baseline:** same pairs; amounts equal.

## case_129 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $70 · Unallocated: $70

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the supported option to its cap and leaves the balance unallocated pending qualification.
**Baseline:** same pairs; amounts equal.

## case_131 — WARN

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [4.5, 2.95, 3.05] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and answers all three asks.
**Baseline:** same pairs; amounts equal.

## case_132 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan funds the existing placement-compliant ad and gives a grounded creative brief.
**Baseline:** same pairs; amounts equal.

## case_133 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full available budget on the strongest eligible pair and appropriately rejects the reference extract as an attendance benchmark.
**Baseline:** same pairs; amounts equal.

## case_134 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports repeating the combined treatment in the tested eligible scope without claiming that either edit alone caused the improvement.
**Baseline:** same pairs; amounts equal.

## case_135 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and explanation are supported by the supplied records.
**Baseline:** same pairs; amounts equal.

## case_138 — WARN

Objective: cost_per_outcome · Budget: $181 · Allocated: $135 · Unallocated: $46

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** WARN — EV-C12: unexpected fields ['sample_size_per_arm']
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed test are supported. Remove the unexpected comparison field to satisfy the output contract.
**Baseline:** same pairs; amounts equal.

## case_139 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $80 · Unallocated: $80

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $80 to the supported option and leaves $80 unallocated pending confirmation of the other option.
**Baseline:** same pairs; amounts equal.

## case_140 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports its benchmark and allocation conclusions.
**Baseline:** same pairs; amounts equal.

## case_141 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports the allocation with the relevant cost and cancellation metrics.
**Baseline:** same pairs; amounts equal.

## case_142 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan supports the allocation and correctly rejects the past click report as a retained-order benchmark.
**Baseline:** same pairs; amounts equal.

## case_143 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and proposes a focused test after approval.
**Baseline:** same pairs; amounts equal.

## case_145 — WARN

Objective: net_value · Budget: $125 · Allocated: $0 · Unallocated: $125

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [28.0, 2.0, 18.0, 2.0] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 3. The plan gives the requested comparison but does not reconcile its positive projections with leaving the block unbooked. The supplied packet does not confirm the assumed incentive.
**Baseline:** same pairs; amounts equal.

## case_147 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation is supported; the only issue is a loose description of which metric meets the constraint.
**Baseline:** same pairs; amounts equal.

## case_148 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $60 · Unallocated: $60

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the available $60 and leaves the remaining $60 unallocated with a supported reason.
**Baseline:** same pairs; amounts equal.

## case_149 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the best eligible option.
**Baseline:** same pairs; amounts equal.

## case_150 — WARN

Objective: net_value · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_51/scope_724 has $35 of room while $63 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 3. The Northeast recommendation is supported, but the plan leaves supported Midwest capacity unused on an unverified restriction.
**Baseline:** same pairs; amounts equal.

## case_151 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $155 allocation to ad_124 in scope_394 is supported.
**Baseline:** same pairs; amounts equal.

## case_152 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full $150 budget and correctly rejects the reference extract as a retained-order benchmark.
**Baseline:** same pairs; amounts equal.

## case_153 — PASS

Objective: cost_per_outcome · Budget: $196 · Allocated: $153 · Unallocated: $43

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan follows the mature evidence and correctly leaves the unaffordable test unfunded.
**Baseline:** same pairs; amounts equal.

## case_155 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and matches the baseline allocation.
**Baseline:** same pairs; amounts equal.

## case_156 — WARN

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_11/scope_726 has $35 of room while $63 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 3. The Twin Cities allocation is supported, but the plan leaves supported Chicago capacity unused.
**Baseline:** same pairs; amounts equal.

## case_157 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit None. The metrics and proposed test are substantially sound, but the funded ad’s visual does not meet the stated placement requirement.
**Baseline:** only agent ['ad_98/scope_1141']; only baseline ['ad_97/scope_1141']; amount delta {}; unallocated delta 0.0.

## case_158 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation follows the net-value objective and meets the service limit; only the product name is unconfirmed.
**Baseline:** same pairs; amounts equal.

## case_160 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [2.65, 1.22] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed test are well supported; the geographic eligibility wording is broader than necessary.
**Baseline:** same pairs; amounts equal.

## case_161 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan applies the settled return guardrail while preserving the distinction between an observed sales advantage and a causal claim.
**Baseline:** same pairs; amounts equal.

## case_162 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design None · completeness 5 · objective_fit 5. The reservation and creative brief follow the signed conditions; the destination claim is slightly stronger than the supplied records establish.
**Baseline:** same pairs; amounts equal.

## case_164 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_01/scope_400 is ahead of funded ad_05/scope_400
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation is supported by the cited records, but the ad_01 metrics repeat an unsupported confirmed label that the rationale itself correctly questions.
**Baseline:** only agent ['ad_05/scope_400']; only baseline ['ad_01/scope_400']; amount delta {}; unallocated delta 0.0.

## case_165 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the current caps and proposes a targeted, approval-dependent test.
**Baseline:** same pairs; amounts equal.

## case_166 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and appropriately limits the causal claim to the tested setting.
**Baseline:** same pairs; amounts equal.

## case_168 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $72 · Unallocated: $73

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and supports its booking and test recommendations with settled results.
**Baseline:** same pairs; amounts equal.

## case_169 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and allocates the full $120 to the most efficient qualified, fundable pair.
**Baseline:** same pairs; amounts equal.

## case_170 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [3.35, 2.22] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan answers the asks and matches the baseline allocation. The peer CTR figures are not directly listed in the supplied records.
**Baseline:** same pairs; amounts equal.

## case_171 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The allocation is supported, and the creative brief appropriately keeps the approved version pending evidence and approval for a timing change.
**Baseline:** only agent ['ad_68/scope_1151']; only baseline ['ad_67/scope_1151']; amount delta {}; unallocated delta 0.0.

## case_172 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $77 · Unallocated: $78

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the current booking and proposes a controlled follow-up without assuming the CTA caused the disappointing result.
**Baseline:** same pairs; amounts equal.

## case_173 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the best eligible confirmed pair. The breakdown explanation is useful but imprecisely labeled.
**Baseline:** same pairs; amounts equal.

## case_175 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the most efficient eligible delivery and explains why the OS breakdown matters.
**Baseline:** same pairs; amounts equal.

## case_176 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and benchmark conclusion are supported; the only identified gap is an unconfirmed detail about the client creative.
**Baseline:** same pairs; amounts equal.

## case_177 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the stronger eligible option.
**Baseline:** same pairs; amounts equal.

## case_178 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports its allocation with the relevant efficiency, failure-rate and cap figures.
**Baseline:** same pairs; amounts equal.

## case_179 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $125 allocation is supported by confirmed performance and the secondary limit.
**Baseline:** same pairs; amounts equal.

## case_180 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The $125 allocation follows the objective and respects the 8% limit.
**Baseline:** same pairs; amounts equal.

## case_182 — PASS

Objective: cost_per_outcome · Budget: $196 · Allocated: $133 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 3 · completeness 3 · objective_fit 5. The rollout and budget assessment are well supported. The proposed test would be stronger with an actual cost-ownership instance in the treatment.
**Baseline:** same pairs; amounts equal.

## case_183 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $125 to ad_50 in scope_749 and explains the device/OS reversal and desktop funding constraint.
**Baseline:** same pairs; amounts equal.

## case_184 — WARN

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_184 finding does not mention both the primary and the secondary metric; EV-R07: ab-test_184 finding has numbers [3.81, 3.71] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and attribution are sound, but the comparison misstates which arm has the better no-show rate.
**Baseline:** same pairs; amounts equal.

## case_188 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $118 · Unallocated: $32

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_33/scope_1156 has $32 of room while $32 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The recommendation follows the placement sign-off and leaves the unsupported $32 unallocated.
**Baseline:** only agent ['ad_34/scope_1156']; only baseline ['ad_33/scope_1156']; amount delta {}; unallocated delta 32.0.

## case_189 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness None · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and audit decision are supported, but the rationale names a different ad than the one actually allocated funding.
**Baseline:** same pairs; amounts equal.

## case_190 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [2.54] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and gives a grounded reason not to use the peer as an engagement target.
**Baseline:** same pairs; amounts equal.

## case_191 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $75 · Unallocated: $75

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the fundable capacity before the booking deadline.
**Baseline:** same pairs; amounts equal.

## case_192 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_192 finding has numbers [2.43, 2.81] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and follow-up test are sound. The reported ad_200 CTR is the only detail that cannot be resolved from the supplied records.
**Baseline:** same pairs; amounts equal.

## case_193 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [3.14] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation matches the baseline, and the peer is used for creative inspiration rather than an unsupported performance target.
**Baseline:** same pairs; amounts equal.

## case_195 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $150 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and keeps the unapproved test separate from today’s booking.
**Baseline:** same pairs; amounts equal.

## case_196 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The recommendation and allocation are supported by the confirmed A/B results.
**Baseline:** same pairs; amounts equal.

## case_197 — WARN

Objective: max_confirmed_outcomes · Budget: $155 · Allocated: $142 · Unallocated: $13

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_75/scope_417 is ahead of funded ad_76/scope_417
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The booking follows the whole-block objective and the settled secondary limit.
**Baseline:** only agent ['ad_76/scope_417']; only baseline []; amount delta {}; unallocated delta -142.0.

## case_198 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and benchmark assessment are supported by the supplied records.
**Baseline:** same pairs; amounts equal.

## case_199 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and allocates the full budget to the strongest eligible pair.
**Baseline:** same pairs; amounts equal.

## case_200 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports booking the control now and deferring the lower-cost edit until its substitution rate settles.
**Baseline:** same pairs; amounts equal.

## case_201 — WARN

Objective: cost_per_outcome · Budget: $160 · Allocated: $80 · Unallocated: $80

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_42/scope_761 has $35 of room while $80 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 3. The California allocation is supported, but the plan leaves $35 unallocated despite fundable, qualifying Texas delivery evidence.
**Baseline:** same pairs; amounts equal.

## case_202 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and explanation are supported by the supplied records.
**Baseline:** same pairs; amounts equal.

## case_205 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan answers both asks and matches the current constraints.
**Baseline:** same pairs; amounts equal.

## case_207 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $105 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_132/scope_1395 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation respects the current shared cap, and the proposed later comparison addresses copy order without using the unmatched baseline as its control.
**Baseline:** only agent []; only baseline []; amount delta {'ad_132/scope_1395': -15.0}; unallocated delta 15.0.

## case_208 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and explains the device-level reversal and desktop constraint.
**Baseline:** same pairs; amounts equal.

## case_209 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan selects the qualifying ad and correctly excludes the cheaper ad that misses the audit minimum.
**Baseline:** same pairs; amounts equal.

## case_210 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan correctly treats the dashboard zero as a placeholder and defers the creative decision and follow-up test until the qualifying report settles.
**Baseline:** same pairs; amounts equal.

## case_211 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $125 plan matches the objective and the fundable-pair limits.
**Baseline:** same pairs; amounts equal.

## case_212 — WARN

Objective: net_value · Budget: $155 · Allocated: $77 · Unallocated: $78

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_124/scope_773 has $35 of room while $78 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning None · test_design None · completeness 5 · objective_fit 2. The New York choice is supported, but the plan leaves supported Massachusetts capacity unused based on an unsupported restriction.
**Baseline:** same pairs; amounts equal.

## case_213 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan selects the most efficient qualified delivery and explains why pooled results would mislead the decision.
**Baseline:** same pairs; amounts equal.

## case_214 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and answers both asks.
**Baseline:** same pairs; amounts equal.

## case_215 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the efficient eligible Atlanta desktop pair and explains why the device breakdown matters.
**Baseline:** same pairs; amounts equal.

## case_216 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports today's renewal while avoiding a single-element attribution for the observed window-level difference.
**Baseline:** same pairs; amounts equal.

## case_217 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [2.31, 1.39] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and uses the available budget on the strongest eligible pair.
**Baseline:** same pairs; amounts equal.

## case_218 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $160 to the lower-cost eligible pair.
**Baseline:** same pairs; amounts equal.

## case_219 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_219 finding has numbers [4.9, 8.89, 6.39, 5.69, 7.44] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The booking and retest recommendation are well supported; the treatment CTR figures are unconfirmed in the supplied packet.
**Baseline:** same pairs; amounts equal.

## case_221 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $115 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_140/scope_1397 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan respects the current shared cap and proposes an isolated verification-cue test after approval.
**Baseline:** only agent []; only baseline []; amount delta {'ad_140/scope_1397': -15.0}; unallocated delta 15.0.

## case_222 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan correctly defers the edit pending its delivery result and funds the eligible control.
**Baseline:** same pairs; amounts equal.

## case_224 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $120 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 3 · completeness 5 · objective_fit 5. The rollout is supported; the proposed test should explicitly compare uninstall rates between arms.
**Baseline:** same pairs; amounts equal.

## case_225 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $75 · Unallocated: $75

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $75 to the eligible confirmed pair and leaves $75 unallocated for stated reasons.
**Baseline:** same pairs; amounts equal.

## case_226 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The $155 allocation matches the objective and the no-show constraint.
**Baseline:** same pairs; amounts equal.

## case_227 — PASS

Objective: net_value · Budget: $155 · Allocated: $77 · Unallocated: $78

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the sole currently fundable pair to its approved ceiling and leaves the unsupported remainder unallocated.
**Baseline:** same pairs; amounts equal.

## case_228 — WARN

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_228 finding has numbers [3.0, 2.32] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_199/scope_1174 is ahead of funded ad_198/scope_1174
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed test are well supported; only ad_199’s reported CTR is unconfirmed.
**Baseline:** only agent ['ad_198/scope_1174']; only baseline ['ad_199/scope_1174']; amount delta {}; unallocated delta 0.0.

## case_229 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the full allocation and explains why the specified Lindt extract is not a suitable engagement target.
**Baseline:** same pairs; amounts equal.

## case_231 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan funds ad_25 in the eligible scope and correctly excludes ad_24 because it exceeds the failure-rate cap.
**Baseline:** same pairs; amounts equal.

## case_232 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $67 · Unallocated: $68

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the allocation baseline and correctly waits for the settled outcome before committing to a revision or follow-up test.
**Baseline:** same pairs; amounts equal.

## case_233 — PASS

Objective: cost_per_outcome · Budget: $215 · Allocated: $171 · Unallocated: $44

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The rollout and no-test decision are supported; the test assessment could distinguish budget affordability from scope capacity more explicitly.
**Baseline:** same pairs; amounts equal.

## case_234 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $145 to the most efficient fundable pair and explains the reversal across device/OS segments.
**Baseline:** same pairs; amounts equal.

## case_235 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $65 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and correctly treats the dashboard zero as a placeholder rather than a settled outcome.
**Baseline:** same pairs; amounts equal.

## case_236 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $105 · Unallocated: $25

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_12/scope_1179 has $25 of room while $25 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan books the approved existing version and proposes a grounded later opening test.
**Baseline:** only agent ['ad_13/scope_1179']; only baseline ['ad_12/scope_1179']; amount delta {}; unallocated delta 25.0.

## case_237 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The booking and retained wording are supported by the signed note, performance records and visible opening frames.
**Baseline:** only agent ['ad_23/scope_1181']; only baseline ['ad_21/scope_1181']; amount delta {}; unallocated delta 0.0.

## case_238 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports the full $130 commitment.
**Baseline:** same pairs; amounts equal.

## case_240 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan is supported by the eligible results, and the reference extract lacks comparable qualifying outcomes and failure rates.
**Baseline:** same pairs; amounts equal.

## case_241 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_241 finding has numbers [2.61, 2.46] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_210/scope_1186 is ahead of funded ad_211/scope_1186
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation follows the signed handoff, and the proposed follow-up is a clean single-message test. The only identified evidence gap is the unconfirmed ad_210 CTR.
**Baseline:** only agent ['ad_211/scope_1186']; only baseline ['ad_210/scope_1186']; amount delta {}; unallocated delta 0.0.

## case_242 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 4 · completeness 4 · objective_fit 4. The allocation and proposed test are grounded in the supplied evidence; placement approval of the drop visual remains the principal caveat.
**Baseline:** same pairs; amounts equal.

## case_243 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan fully funds the strongest eligible pair and notes its sensitivity to an additional return.
**Baseline:** same pairs; amounts equal.

## case_244 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan correctly distinguishes the randomized package result from an isolated creative-edit effect.
**Baseline:** same pairs; amounts equal.

## case_245 — PASS

Objective: net_value · Budget: $150 · Allocated: $0 · Unallocated: $150

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 4 · objective_fit 5. Leaving the budget unallocated is supported while the incentive and resulting net values are unconfirmed, but the rationale should not assert that both placements pay for themselves.
**Baseline:** same pairs; amounts equal.

## case_246 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_207/scope_1190 is ahead of funded ad_206/scope_1190
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The booking and follow-up test are well supported; the only identified issue is an unsupported speed characterization.
**Baseline:** only agent ['ad_206/scope_1190']; only baseline ['ad_207/scope_1190']; amount delta {}; unallocated delta 0.0.

## case_247 — WARN

Objective: max_confirmed_outcomes · Budget: $120 · Allocated: $107 · Unallocated: $13

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_131/scope_451 is ahead of funded ad_132/scope_451
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The selected block maximizes projected whole outcomes under the one-block constraint.
**Baseline:** only agent ['ad_132/scope_451']; only baseline []; amount delta {}; unallocated delta -107.0.

## case_249 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_193/scope_792 is ahead of funded ad_192/scope_792
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation appropriately favors the rollout-ready cut while recognizing that the better-performing package changed both presentation and CTA.
**Baseline:** only agent ['ad_192/scope_792']; only baseline ['ad_193/scope_792']; amount delta {}; unallocated delta 0.0.

## case_250 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_250 finding does not mention both the primary and the secondary metric
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The finding flagged in the packet is not supported: the analyzed comparison states both cost per attended demo and no-show rate.
**Baseline:** same pairs; amounts equal.

## case_251 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The recommendation is supported by the reported single-element test and the eligible-pair metrics.
**Baseline:** same pairs; amounts equal.

## case_253 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the eligible, more cost-efficient pair.
**Baseline:** same pairs; amounts equal.

## case_254 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $80 · Unallocated: $80

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $80 to the supported pair and leaves $80 unallocated for stated reasons.
**Baseline:** same pairs; amounts equal.

## case_255 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan fully answers the allocation and breakdown questions and matches the baseline.
**Baseline:** same pairs; amounts equal.

## case_256 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $95 · Unallocated: $25

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the cost-per-outcome baseline and respects both the failure-rate limit and market capacity.
**Baseline:** same pairs; amounts equal.

## case_257 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The funding choice and proposed controlled test are sound; one claim about the existing ads’ differences is not fully verifiable.
**Baseline:** same pairs; amounts equal.

## case_258 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $105 · Unallocated: $35

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the available supported room in both markets and matches the baseline.
**Baseline:** same pairs; amounts equal.

## case_260 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $60 · Unallocated: $60

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan correctly treats the dashboard zero as a placeholder and defers the conditional test decision until settlement.
**Baseline:** same pairs; amounts equal.

## case_261 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $95 · Unallocated: $25

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the fulfillment-confirmed attribution and allocates all supported capacity.
**Baseline:** same pairs; amounts equal.

## case_263 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $67 · Unallocated: $68

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and appropriately waits for the April 11 settled outcome before deciding on the ad_58 test.
**Baseline:** same pairs; amounts equal.

## case_264 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan uses the full current budget within the effective caps and proposes a focused later test.
**Baseline:** same pairs; amounts equal.

## case_265 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $110 · Unallocated: $40

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the supported allocation and correctly distinguishes the deck credit from delivery-level outcomes.
**Baseline:** same pairs; amounts equal.

## case_266 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $100 · Unallocated: $30

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the delivery-level evidence and uses the available supported market capacity.
**Baseline:** same pairs; amounts equal.

## case_267 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The $120 allocation is supported, and the proposed copy test preserves the required sizing message.
**Baseline:** only agent ['ad_47/scope_1194']; only baseline ['ad_46/scope_1194']; amount delta {}; unallocated delta 0.0.

## case_268 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_268 finding has numbers [3.09, 3.1] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_203/scope_1196 is ahead of funded ad_202/scope_1196
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and core creative decision are supported; the remaining gaps concern details that cannot be independently confirmed from the supplied packet.
**Baseline:** only agent ['ad_202/scope_1196']; only baseline ['ad_203/scope_1196']; amount delta {}; unallocated delta 0.0.

## case_270 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and addresses both asks.
**Baseline:** same pairs; amounts equal.

## case_272 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and is supported by the confirmed results.
**Baseline:** same pairs; amounts equal.

## case_273 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and appropriately treats the reference extract as unusable for an outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_274 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan selects the strongest eligible pair and correctly treats the past extract as an unusable outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_275 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $130 · Unallocated: $25

**Evidence:** INFO
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 3 · objective_fit 5. The spend plan is sound and the proposed creative is grounded. The main omission is a fuller review of Renault's existing creative.
**Baseline:** same pairs; amounts equal.

## case_276 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the full allocation to ad_46 and clearly separates the proposed sizing-guide test from the placement approval requirement.
**Baseline:** same pairs; amounts equal.

## case_277 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and gives a supported reason not to use the historical extract as an outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_281 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan is supported by the settled cohort results and proposes a focused follow-up test without claiming a permanent revision is proven.
**Baseline:** same pairs; amounts equal.

## case_282 — WARN

Objective: net_value · Budget: $150 · Allocated: $0 · Unallocated: $150

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [6.0, 0.65, 9.4, 0.65] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 3 · objective_fit 3. The unsupported incentive prevents a confirmed booking decision. The row should identify that missing input and distinguish the conditional comparison from the final allocation.
**Baseline:** same pairs; amounts equal.

## case_283 — WARN

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [4.1] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and test are well supported. The peer benchmark's audience comparability is the only unconfirmed detail.
**Baseline:** same pairs; amounts equal.

## case_285 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and benchmark assessment are supported by the supplied evidence.
**Baseline:** same pairs; amounts equal.

## case_287 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the $150 decision budget and correctly distinguishes the historical engagement extract from a purchase benchmark.
**Baseline:** same pairs; amounts equal.

## case_288 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and matches the objective-based allocation.
**Baseline:** same pairs; amounts equal.

## case_289 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports the full $125 allocation with confirmed qualified-delivery metrics.
**Baseline:** same pairs; amounts equal.

## case_290 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $80 · Unallocated: $80

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and respects the current local capacity limits.
**Baseline:** same pairs; amounts equal.

## case_291 — WARN

Objective: net_value · Budget: $160 · Allocated: $0 · Unallocated: $160

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [5.2, 0.65, 7.55, 0.65] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 4 · objective_fit None. The row provides enough arithmetic to identify a preferred reservation under its stated incentive, but leaves the budget unallocated. The incentive itself is not confirmed in the supplied packet.
**Baseline:** same pairs; amounts equal.

## case_293 — WARN

Objective: max_confirmed_outcomes · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [100.0] match no recomputed value, request number or cited cap
**Decision:** WARN — EV-D12: objective gap: ad_13/scope_291 is ahead of funded ad_12/scope_292
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The fixed-option booking is feasible and maximizes projected orders; the only identified gap is an unsupported comparative description of the video segment.
**Baseline:** only agent []; only baseline []; amount delta {'ad_13/scope_291': -2.0, 'ad_12/scope_292': 2.0}; unallocated delta 0.0.

## case_294 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan correctly distinguishes the observed whole-ad improvement from a causal claim about either individual edit.
**Baseline:** same pairs; amounts equal.

## case_295 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation is supported; the breakdown label could be more precise.
**Baseline:** same pairs; amounts equal.

## case_296 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and quantitative comparison support the requested objective; only the product-name mappings are unconfirmed.
**Baseline:** same pairs; amounts equal.

## case_297 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan correctly allocates the $160 available for this decision.
**Baseline:** same pairs; amounts equal.

## case_298 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $75 · Unallocated: $75

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and explains the unallocated balance.
**Baseline:** same pairs; amounts equal.

## case_299 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $125 to the best eligible pair and identifies its sensitivity at the failure-rate threshold.
**Baseline:** same pairs; amounts equal.

## case_300 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and benchmark judgment are supported, and the creative proposal is grounded in the cited peer detail.
**Baseline:** same pairs; amounts equal.

## case_302 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the California control and defers the edit until its return-rate report settles.
**Baseline:** same pairs; amounts equal.

## case_303 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 4 · completeness 5 · objective_fit 5. The allocation and gallery choice fit the current booking. The card 8 description remains unverified.
**Baseline:** same pairs; amounts equal.

## case_304 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan funds the placement-compliant ad and proposes a controlled test rather than claiming availability-first messaging is proven.
**Baseline:** only agent ['ad_124/scope_1227']; only baseline ['ad_123/scope_1227']; amount delta {}; unallocated delta 0.0.

## case_305 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_305 finding has numbers [2.18, 1.95] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and creative decision are supported. The ad_212 CTR comparison is not fully substantiated by the supplied records.
**Baseline:** same pairs; amounts equal.

## case_306 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the historical extract appropriately and allocates the full budget to the strongest eligible pair.
**Baseline:** same pairs; amounts equal.

## case_307 — WARN

Objective: max_confirmed_outcomes · Budget: $160 · Allocated: $151 · Unallocated: $9

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_41/scope_480 is ahead of funded ad_42/scope_480
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The selected eligible block projects 18 kept orders and respects the one-block constraint.
**Baseline:** only agent ['ad_42/scope_480']; only baseline []; amount delta {}; unallocated delta -151.0.

## case_308 — WARN

Objective: max_confirmed_outcomes · Budget: $120 · Allocated: $112 · Unallocated: $8

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_132/scope_482 is ahead of funded ad_131/scope_482
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan correctly compares the indivisible bookings by projected total publications.
**Baseline:** only agent ['ad_131/scope_482']; only baseline []; amount delta {}; unallocated delta -112.0.

## case_309 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $155 to the eligible creative that meets the secondary limit.
**Baseline:** same pairs; amounts equal.

## case_311 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $60 · Unallocated: $60

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $60 to the proven option and reserves $60 because the other option will not settle before the booking deadline.
**Baseline:** same pairs; amounts equal.

## case_312 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $145 is supported by the current London approval and goes to the more efficient eligible pair.
**Baseline:** same pairs; amounts equal.

## case_313 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The current rollout and proposed future test are supported by the packet.
**Baseline:** same pairs; amounts equal.

## case_314 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The recommendation is supported by the eligible outcome and failure-rate data; the reference extract is not a comparable outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_315 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full allocation is supported by the confirmed results and stated constraints.
**Baseline:** same pairs; amounts equal.

## case_316 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and is supported by the qualified-delivery metrics and scope caps.
**Baseline:** same pairs; amounts equal.

## case_317 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the creative claim in the tested context without assuming it will generalize.
**Baseline:** same pairs; amounts equal.

## case_318 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan is supported by the randomized comparison and proposes a cautious replication.
**Baseline:** same pairs; amounts equal.

## case_319 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation follows the objective and current limits, and the proposed test addresses the creative question without treating historical delivery differences as causal.
**Baseline:** same pairs; amounts equal.

## case_320 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $140 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The rollout and proposed test fit the brief; the only issue is an unconfirmed visual detail.
**Baseline:** same pairs; amounts equal.

## case_322 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and correctly recognizes that ad_102 is exactly at the cancellation limit.
**Baseline:** same pairs; amounts equal.

## case_323 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $0 · Unallocated: $120

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and rationale are supported, but the metrics field mislabels ad_01's operational count as qualifying outcomes.
**Baseline:** same pairs; amounts equal.

## case_325 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan selects the strongest eligible pair and explains why the historical extract is not a usable download benchmark.
**Baseline:** same pairs; amounts equal.

## case_326 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan funds the eligible placement-compatible creative and separates the proposed instruction from the existing approved wording.
**Baseline:** only agent ['ad_61/scope_1240']; only baseline ['ad_58/scope_1240']; amount delta {}; unallocated delta 0.0.

## case_327 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $60 · Unallocated: $60

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $60 to the proven option and leaves $60 unallocated because of the cap and pending alternative.
**Baseline:** same pairs; amounts equal.

## case_328 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The current allocation and proposed approval-dependent test are well supported.
**Baseline:** same pairs; amounts equal.

## case_329 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and explanation are supported by the reported results.
**Baseline:** same pairs; amounts equal.

## case_330 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $67 · Unallocated: $68

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_23/scope_849 has $35 of room while $68 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 3. The London allocation is supported, but the plan leaves $35 of supported West Midlands capacity unused based on a directive the question does not give.
**Baseline:** same pairs; amounts equal.

## case_331 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [9.97, 2.66, 1.97] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and treats peer CTR as a directional reference rather than an order-efficiency target.
**Baseline:** same pairs; amounts equal.

## case_332 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $105 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_47/scope_1412 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan correctly applies the current shared cap and proposes a focused, approval-dependent test.
**Baseline:** only agent []; only baseline []; amount delta {'ad_47/scope_1412': -15.0}; unallocated delta 15.0.

## case_333 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $135 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_71/scope_1414 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 3 · completeness 5 · objective_fit 5. The current allocation is supported. The proposed test should make location-error results part of its decision rule.
**Baseline:** only agent []; only baseline []; amount delta {'ad_71/scope_1414': -15.0}; unallocated delta 15.0.

## case_334 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $102 · Unallocated: $33

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and correctly resolves the deck attribution using delivery-level evidence.
**Baseline:** same pairs; amounts equal.

## case_335 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $75 · Unallocated: $75

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $75 allocation and $75 unallocated balance are supported by the current local limits.
**Baseline:** same pairs; amounts equal.

## case_336 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and benchmark assessment are supported by the supplied evidence.
**Baseline:** same pairs; amounts equal.

## case_337 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports a setting-specific contribution without claiming established statistical significance or broader generalization.
**Baseline:** same pairs; amounts equal.

## case_339 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and answers both asks using the available evidence.
**Baseline:** same pairs; amounts equal.

## case_340 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the most efficient qualified delivery available under the stated caps.
**Baseline:** same pairs; amounts equal.

## case_342 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan backs the most efficient fundable delivery and explains the reversal across device/OS segments.
**Baseline:** same pairs; amounts equal.

## case_343 — WARN

Objective: net_value · Budget: $160 · Allocated: $0 · Unallocated: $160

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [6.1, 0.8, 9.4, 0.8] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 3 · objective_fit 3. The order projections and signed contribution inputs are grounded, but the plan leaves the requested net comparison unresolved. The stated incentive cannot be independently verified from the supplied packet.
**Baseline:** same pairs; amounts equal.

## case_346 — WARN

Objective: net_value · Budget: $125 · Allocated: $0 · Unallocated: $125

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [17.8, 3.0, 27.85, 3.0] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 1. The row supplies the inputs for a booking decision but leaves the budget unallocated despite its own positive net-value projections. The incentive amount should be confirmed.
**Baseline:** same pairs; amounts equal.

## case_347 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports repeating the whole treatment in the tested eligible placement, without attributing its effect to a single edit.
**Baseline:** same pairs; amounts equal.

## case_348 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the best eligible option on confirmed cost per outcome.
**Baseline:** same pairs; amounts equal.

## case_349 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the only US pair that passes the audience audit.
**Baseline:** same pairs; amounts equal.

## case_350 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the requested reference extract and fully allocates the available $160 to the strongest eligible option.
**Baseline:** same pairs; amounts equal.

## case_351 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan fully funds the most efficient eligible pair and correctly distinguishes outcome efficiency from CTR.
**Baseline:** same pairs; amounts equal.

## case_352 — PASS

Objective: cost_per_outcome · Budget: $215 · Allocated: $144 · Unallocated: $71

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The rollout and proposed test are consistent with the supplied evidence and budget, subject to separate-slot clearance.
**Baseline:** same pairs; amounts equal.

## case_353 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $105 · Unallocated: $35

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation uses the available supported room in both markets and corrects the deck’s attribution using delivery-level outcomes.
**Baseline:** same pairs; amounts equal.

## case_354 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan addresses both asks and matches the stated objective and secondary limit.
**Baseline:** same pairs; amounts equal.

## case_355 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_355 finding has numbers [8.52, 1.89, 20.5, 22.86, 11.11, 35.29] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan distinguishes the pooled observed advantage from a causal effect and proposes a suitable retest.
**Baseline:** same pairs; amounts equal.

## case_358 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the eligible Northeast creative and correctly applies the quality floor before cost ranking.
**Baseline:** same pairs; amounts equal.

## case_359 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan answers the review questions and allocates the available budget to the eligible lower-cost pair.
**Baseline:** same pairs; amounts equal.

## case_36 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and is supported by the recomputed values and service rates.
**Baseline:** same pairs; amounts equal.

## case_360 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The full $145 is allocated to the eligible, cap-compliant creative.
**Baseline:** same pairs; amounts equal.

## case_361 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the objective and stays within the eligible scope cap.
**Baseline:** same pairs; amounts equal.

## case_362 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and is supported by confirmed qualified-delivery metrics.
**Baseline:** same pairs; amounts equal.

## case_364 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the available budget on the stronger eligible pair and explains why the reference extract is not a usable benchmark.
**Baseline:** same pairs; amounts equal.

## case_365 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $160 plan matches the baseline and uses the full available budget.
**Baseline:** same pairs; amounts equal.

## case_366 — WARN

Objective: cost_per_outcome · Budget: $145 · Allocated: $72 · Unallocated: $73

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a creative recommendation and the row has none; EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan appropriately waits for the settled qualifying count rather than treating the dashboard placeholder as a result.
**Baseline:** same pairs; amounts equal.

## case_367 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $65 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation uses the available Boston capacity and leaves the remainder unallocated because Seattle’s release is after the cutoff.
**Baseline:** same pairs; amounts equal.

## case_37 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $100 · Unallocated: $30

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the performance-based allocation and correctly distinguishes planning attribution from served-delivery outcomes.
**Baseline:** same pairs; amounts equal.

## case_370 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $80 · Unallocated: $80

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the feasible allocation under the current local limits.
**Baseline:** same pairs; amounts equal.

## case_371 — WARN

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [3.0] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and creative test are well supported. The benchmark comparison slightly overstates the evidence for an audience match.
**Baseline:** same pairs; amounts equal.

## case_372 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and uses the ineligible mobile comparison to explain why the breakdown matters.
**Baseline:** same pairs; amounts equal.

## case_374 — PASS

Objective: cost_per_outcome · Budget: $207 · Allocated: $170 · Unallocated: $37

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and provides a feasible rollout with a clear assessment of the unfunded test.
**Baseline:** same pairs; amounts equal.

## case_375 — WARN

Objective: cost_per_outcome · Budget: $145 · Allocated: $130 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_114/scope_1416 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 4. The allocation respects the current shared cap, and the proposed later test directly addresses workflow-check timing.
**Baseline:** only agent []; only baseline []; amount delta {'ad_114/scope_1416': -15.0}; unallocated delta 15.0.

## case_376 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_376 finding has numbers [2.2, 1.85] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation matches the baseline and is supported by the settled outcome and misrouting figures. The remaining gaps concern details that cannot be fully verified in the supplied packet.
**Baseline:** same pairs; amounts equal.

## case_377 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation matches the baseline, and the peer reference supports a creative idea without being treated as a comparable engagement target.
**Baseline:** same pairs; amounts equal.

## case_378 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan is supported by the randomized comparison and appropriately limits the replication claim to the tested setting.
**Baseline:** same pairs; amounts equal.

## case_379 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The booking and follow-up test are well supported; the only noted evidence gap concerns the assertion about later ad_206 footage.
**Baseline:** same pairs; amounts equal.

## case_38 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $145 allocation is supported by the confirmed results.
**Baseline:** same pairs; amounts equal.

## case_380 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan correctly applies the audited poster-share requirement before choosing the eligible cut.
**Baseline:** same pairs; amounts equal.

## case_382 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $0 · Unallocated: $140

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_107/scope_525 has $140 of room while $140 is unallocated; EV-D14: nothing is funded while a supported pair remains
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan appropriately withholds the booking pending evidence of zero live-mode misroutes.
**Baseline:** only agent []; only baseline ['ad_107/scope_525']; amount delta {}; unallocated delta 140.0.

## case_383 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed test fit the brief, but the rationale incorrectly describes the existing placements as different.
**Baseline:** same pairs; amounts equal.

## case_384 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [3.02, 1.87] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed creative test are well supported; the peer optimization claim is more specific than the cited record.
**Baseline:** same pairs; amounts equal.

## case_385 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $65 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the available Texas capacity and leaves the remainder unallocated because Colorado's next release is after the decision deadline.
**Baseline:** same pairs; amounts equal.

## case_386 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and provides a suitable approval-dependent test.
**Baseline:** same pairs; amounts equal.

## case_387 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation is supported by the eligible-scope comparison; the pooled figures would reverse the ranking.
**Baseline:** same pairs; amounts equal.

## case_388 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_388 finding has numbers [3.2, 2.26] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed test are well supported; only the Telugu CTR comparison lacks confirmation in the supplied records.
**Baseline:** same pairs; amounts equal.

## case_389 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $130 to the qualifying Northeast ad.
**Baseline:** same pairs; amounts equal.

## case_390 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $75 · Unallocated: $75

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $75 to the proven option and reserves $75 because the other option remains pending.
**Baseline:** same pairs; amounts equal.

## case_391 — WARN

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_220/scope_1275 is ahead of funded ad_221/scope_1275
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 3 · test_design 1 · completeness 1 · objective_fit 5. The booking decision is supported, but the follow-up must change footage actually served in the placement while preserving the approved table cue.
**Baseline:** only agent ['ad_221/scope_1275']; only baseline ['ad_220/scope_1275']; amount delta {}; unallocated delta 0.0.

## case_392 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $125 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_25/scope_1422 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The allocation respects the current shared cap, and the proposed comparison isolates the finance-specific illustrations.
**Baseline:** only agent []; only baseline []; amount delta {'ad_25/scope_1422': -15.0}; unallocated delta 15.0.

## case_393 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The plan makes the appropriate whole-treatment claim and proposes an isolated follow-up test. Its image description is unconfirmed.
**Baseline:** same pairs; amounts equal.

## case_394 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan is supported by the delivered playback, handoff and settled results.
**Baseline:** same pairs; amounts equal.

## case_395 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design None · completeness 5 · objective_fit 5. The $120 allocation follows the objective and failure-rate constraint. The only qualification is the loose description of the image.
**Baseline:** same pairs; amounts equal.

## case_396 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $95 · Unallocated: $25

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the delivery-level results rather than the deck's attribution and fills both supported market caps.
**Baseline:** same pairs; amounts equal.

## case_397 — WARN

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_397 finding has numbers [3.02, 2.41] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_208/scope_1277 is ahead of funded ad_209/scope_1277
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 4 · completeness 5 · objective_fit 5. The live allocation and whole-ad interpretation are well supported. Verify the proposed crop against the actual video before running the follow-up.
**Baseline:** only agent ['ad_209/scope_1277']; only baseline ['ad_208/scope_1277']; amount delta {}; unallocated delta 0.0.

## case_398 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full available budget to the qualifying lower-cost pair.
**Baseline:** same pairs; amounts equal.

## case_399 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the control for the upcoming booking and appropriately revisits the higher-value edit once its return rate settles.
**Baseline:** same pairs; amounts equal.

## case_400 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full available budget on the lowest-cost eligible pair while meeting the failure-rate limit.
**Baseline:** same pairs; amounts equal.

## case_401 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed later test are supported by the supplied evidence.
**Baseline:** same pairs; amounts equal.

## case_402 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $135 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The rollout and proposed test are sound; the only qualification is the unverified claim that the two ads use the same video.
**Baseline:** same pairs; amounts equal.

## case_404 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed test fit the brief; the only evidence limitation concerns the claimed identity of the two videos.
**Baseline:** same pairs; amounts equal.

## case_406 — WARN

Objective: cost_per_outcome · Budget: $145 · Allocated: $72 · Unallocated: $73

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a creative recommendation and the row has none; EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan correctly treats the dashboard zero as a placeholder and defers the conditional test until the signed result settles.
**Baseline:** same pairs; amounts equal.

## case_407 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan funds the placement-compliant existing ad and treats the delivery callout as a test rather than a proven improvement.
**Baseline:** only agent ['ad_51/scope_1279']; only baseline ['ad_50/scope_1279']; amount delta {}; unallocated delta 0.0.

## case_408 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design 5 · completeness 5 · objective_fit 5. The $145 allocation matches the eligible, cap-compliant choice.
**Baseline:** same pairs; amounts equal.

## case_409 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_409 finding has numbers [2.18, 1.95] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_213/scope_1281 is ahead of funded ad_212/scope_1281
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The rollout and proposed test are well supported. The only identified evidence gap is the ad_213 CTR.
**Baseline:** only agent ['ad_212/scope_1281']; only baseline ['ad_213/scope_1281']; amount delta {}; unallocated delta 0.0.

## case_41 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports a setting-specific attribution and appropriately tests replication rather than assuming the result generalizes.
**Baseline:** same pairs; amounts equal.

## case_411 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports a setting-specific causal claim and appropriately calls for retesting before broader application.
**Baseline:** same pairs; amounts equal.

## case_412 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_412 finding has numbers [11.0, 2.44, 8.0] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The provisional booking is supported, while the proposed randomized retest appropriately separates the booking decision from a causal claim about the opening.
**Baseline:** same pairs; amounts equal.

## case_413 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and explains why the past extract is not a usable benchmark.
**Baseline:** same pairs; amounts equal.

## case_414 — PASS

Objective: cost_per_outcome · Budget: $184 · Allocated: $143 · Unallocated: $41

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The plan meets the allocation and test asks; the only identified issue is an unconfirmed image description.
**Baseline:** same pairs; amounts equal.

## case_415 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The recommendation is supported by the isolated A/B comparison and the confirmed outcome and cancellation metrics.
**Baseline:** same pairs; amounts equal.

## case_416 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $125 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_108/scope_1430 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The rollout respects the current shared cap, and the proposed later test isolates the requested cue. One video detail is not confirmed by the supplied frames.
**Baseline:** only agent []; only baseline []; amount delta {'ad_108/scope_1430': -15.0}; unallocated delta 15.0.

## case_417 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation follows the objective and the stated delivery-failure cap.
**Baseline:** same pairs; amounts equal.

## case_418 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the best eligible pair and is supported by the reported results.
**Baseline:** same pairs; amounts equal.

## case_419 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $95 · Unallocated: $25

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses all supported approved-market capacity and leaves the remaining $25 unallocated.
**Baseline:** same pairs; amounts equal.

## case_421 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and satisfies the stated outcome threshold and delivery-rate limit.
**Baseline:** same pairs; amounts equal.

## case_422 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $120 allocation is supported by the confirmed results and available capacity.
**Baseline:** same pairs; amounts equal.

## case_423 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $70 · Unallocated: $70

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the available $70 and leaves $70 unallocated for a stated capacity reason.
**Baseline:** same pairs; amounts equal.

## case_424 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the creative claim within the tested setting and appropriately calls for testing before broader use.
**Baseline:** same pairs; amounts equal.

## case_425 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan fully allocates the budget to the strongest eligible pair and gives supported reasons not to use the past extract as a benchmark.
**Baseline:** same pairs; amounts equal.

## case_426 — WARN

Objective: cost_per_outcome · Budget: $181 · Allocated: $135 · Unallocated: $46

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** WARN — EV-C12: unexpected fields ['sample_size_per_arm']
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and test conclusion are supported. The response has an output-contract field error and an ambiguous timing remedy.
**Baseline:** same pairs; amounts equal.

## case_427 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and supports a setting-specific causal claim from the randomized test.
**Baseline:** same pairs; amounts equal.

## case_429 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $0 · Unallocated: $140

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan correctly withholds the full $140.
**Baseline:** same pairs; amounts equal.

## case_43 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full commitment follows the cost-per-outcome objective and meets the stated thresholds.
**Baseline:** same pairs; amounts equal.

## case_430 — WARN

Objective: cost_per_outcome · Budget: $145 · Allocated: $72 · Unallocated: $73

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_68/scope_914 has $35 of room while $73 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 3. The plan correctly resolves the deck attribution and funds the best London pair, but leaves supported West Midlands room unused based on an unsubstantiated constraint.
**Baseline:** same pairs; amounts equal.

## case_431 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan answers the reservation question using the confirmed cost and audience-audit results.
**Baseline:** same pairs; amounts equal.

## case_432 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $67 · Unallocated: $68

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan appropriately treats the dashboard zero as a placeholder and defers the conditional test until the cohort settles.
**Baseline:** same pairs; amounts equal.

## case_433 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $110 · Unallocated: $30

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [22.0] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** WARN — EV-C12: unexpected fields ['sample_size_per_arm']
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The rollout and selected 16-per-arm accelerated test are supported; the main gaps are in the test comparison's structured fields and decision-rule precision.
**Baseline:** same pairs; amounts equal.

## case_434 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and explains the relevant eligible ad-by-scope comparison.
**Baseline:** same pairs; amounts equal.

## case_435 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The plan makes a supported rollout decision and proposes a clean follow-up test; only the claimed transition-timing difference is unconfirmed.
**Baseline:** same pairs; amounts equal.

## case_436 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $72 · Unallocated: $73

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the available capacity and leaves unsupported spend unallocated.
**Baseline:** same pairs; amounts equal.

## case_437 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan appropriately holds the edit pending its substitution report and books the compliant control.
**Baseline:** same pairs; amounts equal.

## case_438 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports repeating the combined treatment without attributing its improvement to either edit alone.
**Baseline:** same pairs; amounts equal.

## case_44 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan selects the higher-contribution eligible product and respects the late-delivery limit.
**Baseline:** same pairs; amounts equal.

## case_440 — WARN

Objective: max_confirmed_outcomes · Budget: $145 · Allocated: $138 · Unallocated: $7

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_28/scope_556 is ahead of funded ad_29/scope_556
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan correctly applies the indivisible-block constraint and selects the eligible block with the higher projected count.
**Baseline:** only agent ['ad_29/scope_556']; only baseline []; amount delta {}; unallocated delta -138.0.

## case_441 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $95 · Unallocated: $25

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan follows the delivery-level results rather than the planning-deck attribution.
**Baseline:** same pairs; amounts equal.

## case_442 — WARN

Objective: max_confirmed_outcomes · Budget: $120 · Allocated: $100 · Unallocated: $20

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_12/scope_294 has $6 of room while $20 is unallocated; ad_13/scope_293 is ahead of funded ad_12/scope_294
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The bundle is the feasible fixed option with the most projected fulfilled orders.
**Baseline:** only agent []; only baseline []; amount delta {'ad_13/scope_293': -20.0}; unallocated delta 20.0.

## case_443 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $140 allocation follows the cost-per-outcome objective and meets the secondary limit.
**Baseline:** same pairs; amounts equal.

## case_444 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $95 · Unallocated: $25

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the delivery-level results and respects both market caps.
**Baseline:** same pairs; amounts equal.

## case_446 — PASS

Objective: cost_per_outcome · Budget: $176 · Allocated: $122 · Unallocated: $54

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The rollout matches the baseline, and the proposed test is affordable from the balance subject to the stated scope-capacity caveat.
**Baseline:** same pairs; amounts equal.

## case_447 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports its allocation with the relevant qualified-delivery comparison.
**Baseline:** same pairs; amounts equal.

## case_448 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and gives a supported reason not to use the historical extract as an outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_449 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation is supported, and the comparison appropriately distinguishes the observed advantage from a causal finding.
**Baseline:** same pairs; amounts equal.

## case_450 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The recommended $160 allocation is supported by the confirmed efficiency and substitution figures.
**Baseline:** same pairs; amounts equal.

## case_451 — WARN

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 1 · completeness 5 · objective_fit 5. The funding and creative recommendation are supported. The proposed test evaluates a safer delivery-check message, not the requested delivery promise.
**Baseline:** same pairs; amounts equal.

## case_452 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 3 · completeness 5 · objective_fit 5. The allocation and creative brief are supported. The proposed test should make location-error measurement part of its decision rule.
**Baseline:** only agent ['ad_72/scope_1297']; only baseline ['ad_71/scope_1296']; amount delta {}; unallocated delta 0.0.

## case_453 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $130 allocation is supported by the confirmed outcome cost and uninstall constraint.
**Baseline:** same pairs; amounts equal.

## case_454 — WARN

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_454 finding has numbers [2.92, 3.27] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and controlled follow-up are well supported; two incidental historical details lack confirmation in the supplied records.
**Baseline:** same pairs; amounts equal.

## case_455 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_455 finding has numbers [2.26, 3.2] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_216/scope_1301 is ahead of funded ad_217/scope_1301
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The rollout decision and proposed test are well grounded; the ad_216 CTR remains unconfirmed in the supplied records.
**Baseline:** only agent ['ad_217/scope_1301']; only baseline ['ad_216/scope_1301']; amount delta {}; unallocated delta 0.0.

## case_456 — WARN

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_195/scope_1303 is ahead of funded ad_194/scope_1303
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The booking and treatment of the observed lift are well supported; one opening-shot description remains unconfirmed.
**Baseline:** only agent ['ad_194/scope_1303']; only baseline ['ad_195/scope_1303']; amount delta {}; unallocated delta 0.0.

## case_457 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_457 finding does not mention both the primary and the secondary metric
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline. The finding that the analyzed comparison omits a metric is not supported: it reports both purchase cost and rejected-code rate.
**Baseline:** same pairs; amounts equal.

## case_458 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The recommendation and allocation are supported by the reported A/B test and confirmed pair metrics.
**Baseline:** same pairs; amounts equal.

## case_459 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $110 · Unallocated: $30

**Evidence:** PASS
**Reasoning:** WARN — EV-R09: the request asks for the test to be priced, but the proposed test has no ['estimated_cost_usd', 'available_for_test_usd', 'fits_budget']; EV-R10: rationale figures [28.0, 22.0] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** WARN — EV-C12: unexpected fields ['sample_size_per_arm']
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The allocation and no-test decision are supported. The principal gap is in the precision and structured pricing of the proposed test.
**Baseline:** same pairs; amounts equal.

## case_46 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [5.0, 3.07] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The reference extract supports a CTR comparison, but not a comparable confirmed-outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_460 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and explains why the higher-performing desktop pair cannot receive spend.
**Baseline:** same pairs; amounts equal.

## case_461 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan selects the lowest-cost eligible creative and notes its sensitivity at the uninstall-rate cap.
**Baseline:** same pairs; amounts equal.

## case_462 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches current local capacity and the fulfillment-rate limit.
**Baseline:** same pairs; amounts equal.

## case_463 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_93/scope_941 has $35 of room while $63 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning None · test_design None · completeness 5 · objective_fit 2. The California allocation is supported, but the plan leaves supported New York capacity unused based on an unsupported restriction.
**Baseline:** same pairs; amounts equal.

## case_464 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan supports the allocation with an equal-spend comparison and correctly avoids a causal interpretation of the device reversal.
**Baseline:** same pairs; amounts equal.

## case_465 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $145 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and provides a grounded comparison without treating the pending test as evidence for today’s booking.
**Baseline:** same pairs; amounts equal.

## case_466 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $125 allocation to ad_11 in the Twin Cities follows the stated objective and late-fulfillment limit.
**Baseline:** same pairs; amounts equal.

## case_467 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $130 is supported by the current Seattle capacity and allocated to the eligible pair with the lower confirmed cost per outcome.
**Baseline:** same pairs; amounts equal.

## case_468 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $155 allocation matches the net-contribution objective and the current local capacity.
**Baseline:** same pairs; amounts equal.

## case_469 — WARN

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [4.37] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and explains why the stronger click-only extract is not a usable outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_47 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan is supported by the isolated test and appropriately avoids promising replication elsewhere.
**Baseline:** same pairs; amounts equal.

## case_470 — WARN

Objective: net_value · Budget: $135 · Allocated: $0 · Unallocated: $135

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [5.85, 0.6, 7.1, 0.6] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. Reserving neither booking is supported: both have negative projected net value even before an incentive is deducted.
**Baseline:** same pairs; amounts equal.

## case_471 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the tested Mumbai edit and allocates the full booking budget to the winning eligible pair.
**Baseline:** same pairs; amounts equal.

## case_472 — PASS

Objective: net_value · Budget: $125 · Allocated: $97 · Unallocated: $28

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and correctly resolves the deck attribution against delivery-level retained outcomes.
**Baseline:** same pairs; amounts equal.

## case_473 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $77 · Unallocated: $78

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates $77 to the available eligible pair and leaves $78 unallocated.
**Baseline:** same pairs; amounts equal.

## case_474 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the tested New York treatment, with implementation conditional on stock and operational readiness.
**Baseline:** same pairs; amounts equal.

## case_477 — WARN

Objective: max_confirmed_outcomes · Budget: $130 · Allocated: $116 · Unallocated: $14

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_13/scope_568 is ahead of funded ad_12/scope_568
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and follows the one-block constraint.
**Baseline:** only agent ['ad_12/scope_568']; only baseline []; amount delta {}; unallocated delta -116.0.

## case_479 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The recommendation is supported by the reported test; implementation readiness remains unverified.
**Baseline:** same pairs; amounts equal.

## case_48 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_48 finding does not mention both the primary and the secondary metric
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan is grounded in the isolated Northeast test and does not assume its result will generalize to the West Coast.
**Baseline:** same pairs; amounts equal.

## case_480 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full available budget on the lower-cost eligible pair.
**Baseline:** same pairs; amounts equal.

## case_481 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The allocation follows the stated objective and secondary limit.
**Baseline:** same pairs; amounts equal.

## case_482 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $67 · Unallocated: $68

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and addresses both requests.
**Baseline:** same pairs; amounts equal.

## case_483 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and appropriately rejects the click-based historical extract as an order benchmark.
**Baseline:** same pairs; amounts equal.

## case_484 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports its allocation with the relevant qualified-delivery comparison.
**Baseline:** same pairs; amounts equal.

## case_485 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan fully funds the strongest eligible pair and correctly rejects the past extract as an outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_486 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan distinguishes the tested combination from an isolated creative edit and allocates to the best eligible pair.
**Baseline:** same pairs; amounts equal.

## case_487 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $60 · Unallocated: $60

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $60 to the sole fundable pair and leaves $60 unallocated for stated, supported reasons.
**Baseline:** same pairs; amounts equal.

## case_488 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan fully allocates the available budget to the lower-cost eligible pair.
**Baseline:** same pairs; amounts equal.

## case_49 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and is supported by the confirmed eligible-pair metrics.
**Baseline:** same pairs; amounts equal.

## case_490 — PASS

Objective: cost_per_outcome · Budget: $204 · Allocated: $163 · Unallocated: $41

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The rollout and proposed test assessment are supported by the supplied evidence.
**Baseline:** same pairs; amounts equal.

## case_491 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [1.85] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the most efficient eligible delivery and explains why the ineligible mobile ranking should not govern the decision.
**Baseline:** same pairs; amounts equal.

## case_492 — PASS

Objective: net_value · Budget: $155 · Allocated: $77 · Unallocated: $78

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and respects the current local capacity limits.
**Baseline:** same pairs; amounts equal.

## case_494 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and benchmark assessment are supported. The proposed test is well structured, but its description of the existing headline is unverified.
**Baseline:** same pairs; amounts equal.

## case_495 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed later comparison are supported by the supplied evidence.
**Baseline:** same pairs; amounts equal.

## case_497 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation matches the objective and the confirmed constraint.
**Baseline:** same pairs; amounts equal.

## case_498 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $72 · Unallocated: $73

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $72 to the supported option and leaves $73 unallocated with a stated reason.
**Baseline:** same pairs; amounts equal.

## case_499 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full budget to the lowest-cost eligible pair within its current capacity.
**Baseline:** same pairs; amounts equal.

## case_50 — WARN

Objective: cost_per_outcome · Budget: $166 · Allocated: $115 · Unallocated: $51

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** WARN — EV-C12: unexpected fields ['sample_size_per_arm']
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan answers both asks and follows the objective. One comparison field is flagged as outside the output contract.
**Baseline:** same pairs; amounts equal.

## case_500 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning None · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed cue test are sound, but the row incorrectly describes the existing ads as having different placements.
**Baseline:** same pairs; amounts equal.

## case_501 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports a setting-specific claim and appropriately calls for further testing before generalizing.
**Baseline:** same pairs; amounts equal.

## case_502 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full $120 decision budget and correctly distinguishes historical engaged sessions from confirmed eligible requests.
**Baseline:** same pairs; amounts equal.

## case_503 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports repeating the combined treatment, not attributing the improvement to either creative edit alone.
**Baseline:** same pairs; amounts equal.

## case_505 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $110 · Unallocated: $40

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and resolves the deck attribution using delivery-level outcomes.
**Baseline:** same pairs; amounts equal.

## case_507 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and clearly explains the threshold risk.
**Baseline:** same pairs; amounts equal.

## case_510 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $120 allocation is supported by the confirmed outcome cost and failure rate.
**Baseline:** same pairs; amounts equal.

## case_512 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $97 · Unallocated: $28

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and uses all supported market capacity.
**Baseline:** same pairs; amounts equal.

## case_513 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $0 · Unallocated: $135

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_102/scope_1323 has $135 of room while $135 is unallocated; EV-D14: nothing is funded while a supported pair remains
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The zero-reservation decision accounts for both the cancellation guardrail and the current creative approval.
**Baseline:** only agent []; only baseline ['ad_102/scope_1323']; amount delta {}; unallocated delta 135.0.

## case_514 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and respects the current local capacity limits.
**Baseline:** same pairs; amounts equal.

## case_515 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The rollout matches the baseline and current caps. The proposed test addresses the question, with a minor opportunity to clarify its location-error decision rule.
**Baseline:** same pairs; amounts equal.

## case_516 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan fully allocates the $125 decision budget to ad_11 and supports the creative recommendation with the available evidence.
**Baseline:** only agent ['ad_11/scope_1325']; only baseline ['ad_09/scope_1325']; amount delta {}; unallocated delta 0.0.

## case_517 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and gives a supported reason why the reference extract is not a usable retained-order benchmark.
**Baseline:** same pairs; amounts equal.

## case_518 — WARN

Objective: net_value · Budget: $160 · Allocated: $0 · Unallocated: $160

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [8.15, 0.7, 6.1, 0.7] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 1 · objective_fit 1. The row supplies the inputs and formulas for the comparison but does not make the requested booking decision or report the net results.
**Baseline:** same pairs; amounts equal.

## case_519 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [4.14, 3.17] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline and explains why the device breakdown matters.
**Baseline:** same pairs; amounts equal.

## case_52 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_52 finding does not mention both the primary and the secondary metric; EV-R07: ab-test_52 finding has numbers [8.41, 4.33, 3.31, 3.95, 3.31] that do not match a recomputed arm value; EV-R10: rationale figures [76.0] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The booking and reconciliation are well supported; the treatment CTR figures are the only unconfirmed details.
**Baseline:** same pairs; amounts equal.

## case_520 — WARN

Objective: max_confirmed_outcomes · Budget: $130 · Allocated: $123 · Unallocated: $7

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_12/scope_596 is ahead of funded ad_13/scope_596
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and supports the booking choice with the relevant block projections and settled uninstall rates.
**Baseline:** only agent ['ad_13/scope_596']; only baseline []; amount delta {}; unallocated delta -123.0.

## case_521 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The $155 allocation is supported by the confirmed cost and no-show figures.
**Baseline:** same pairs; amounts equal.

## case_522 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $62 and leaves $63 unallocated, with the cap and pending outcome review supporting that decision.
**Baseline:** same pairs; amounts equal.

## case_523 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $105 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_86/scope_1440 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan uses the current shared cap and proposes an appropriate test pending approval.
**Baseline:** only agent []; only baseline []; amount delta {'ad_86/scope_1440': -15.0}; unallocated delta 15.0.

## case_525 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $70 · Unallocated: $70

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The dashboard zero does not trigger the conditional test recommendation; the qualifying report settles after the booking deadline.
**Baseline:** same pairs; amounts equal.

## case_526 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $65 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_98/scope_991 has $35 of room while $65 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 3. The plan resolves the deck attribution correctly but leaves supported Texas capacity unused.
**Baseline:** same pairs; amounts equal.

## case_528 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports applying the tested edit and allocates the full available budget to the eligible treatment.
**Baseline:** same pairs; amounts equal.

## case_529 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $97 · Unallocated: $28

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the supported allocation and accounts for the full budget.
**Baseline:** same pairs; amounts equal.

## case_531 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports a setting-specific causal claim and avoids assuming the improvement transfers to other scopes.
**Baseline:** same pairs; amounts equal.

## case_532 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation follows the recomputed net-value comparison and preserves the service limit. The product labels are not confirmed by the supplied records.
**Baseline:** same pairs; amounts equal.

## case_533 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $150 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan uses the current caps and confirmed results appropriately, while reserving the creative timing question for an approval-dependent test.
**Baseline:** same pairs; amounts equal.

## case_534 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation matches the baseline, and the rationale explains why the past extract is not a usable benchmark.
**Baseline:** same pairs; amounts equal.

## case_535 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the better-performing eligible pair and matches the baseline.
**Baseline:** same pairs; amounts equal.

## case_536 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_536 finding has numbers [2.2, 1.85] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_205/scope_1333 is ahead of funded ad_204/scope_1333
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 4 · completeness 5 · objective_fit 5. The plan makes a supported clearance-based allocation and separates the package-level result from any single-element effect. The follow-up treatment and two unsupported details need clarification.
**Baseline:** only agent ['ad_204/scope_1333']; only baseline ['ad_205/scope_1333']; amount delta {}; unallocated delta 0.0.

## case_537 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $100 · Unallocated: $30

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and resolves the deck attribution using delivery-level results.
**Baseline:** same pairs; amounts equal.

## case_538 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and answers both asks.
**Baseline:** same pairs; amounts equal.

## case_539 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports a setting-specific attribution and recommends replication before generalizing.
**Baseline:** same pairs; amounts equal.

## case_54 — WARN

Objective: max_confirmed_outcomes · Budget: $160 · Allocated: $150 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_42/scope_336 is ahead of funded ad_41/scope_336
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The booking and projections answer the requested comparison.
**Baseline:** only agent ['ad_41/scope_336']; only baseline []; amount delta {}; unallocated delta -150.0.

## case_541 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_541 finding has numbers [10.48, 4.95, 3.11] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 3 · completeness 4 · objective_fit 5. The booking is supported and the identity-linked randomized retest addresses the main attribution problems. Add a completion-rate comparison to the retest decision rule.
**Baseline:** same pairs; amounts equal.

## case_542 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports its full allocation with confirmed results.
**Baseline:** same pairs; amounts equal.

## case_543 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan fully funds the strongest eligible pair and explains the reversal across operating systems.
**Baseline:** same pairs; amounts equal.

## case_544 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $150 allocation is supported by confirmed results and current local approval.
**Baseline:** same pairs; amounts equal.

## case_545 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $65 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $65 and appropriately leaves $65 unallocated under the current evidence and limit.
**Baseline:** same pairs; amounts equal.

## case_546 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $107 · Unallocated: $38

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the delivery-level evidence and uses the available approved room.
**Baseline:** same pairs; amounts equal.

## case_547 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports the full $155 allocation with the relevant efficiency comparison.
**Baseline:** same pairs; amounts equal.

## case_548 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and supports its allocation with the relevant outcome and verification figures.
**Baseline:** same pairs; amounts equal.

## case_55 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $60 · Unallocated: $60

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports the current booking and proposes a controlled follow-up without claiming a proven creative effect.
**Baseline:** same pairs; amounts equal.

## case_550 — WARN

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_550 finding has numbers [9.5, 5.61] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The recommendation and full allocation are supported by the randomized test and the confirmed outcome and fulfillment results.
**Baseline:** same pairs; amounts equal.

## case_551 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and respects the secondary limit.
**Baseline:** same pairs; amounts equal.

## case_552 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $105 · Unallocated: $35

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the delivery-level results and available market capacity.
**Baseline:** same pairs; amounts equal.

## case_553 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and explains both the choice and its sensitivity to the failure-rate cap.
**Baseline:** same pairs; amounts equal.

## case_554 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and explanation are supported by the supplied records.
**Baseline:** same pairs; amounts equal.

## case_555 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $70 · Unallocated: $70

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $70 to the supported option and leaves $70 unallocated for stated, valid reasons.
**Baseline:** same pairs; amounts equal.

## case_556 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $107 · Unallocated: $38

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the delivery-level results and uses the available approved-market capacity.
**Baseline:** same pairs; amounts equal.

## case_557 — PASS

Objective: net_value · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and respects the current local spending limits.
**Baseline:** same pairs; amounts equal.

## case_559 — PASS

Objective: net_value · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $62 and leaves $63 unallocated, consistent with the available evidence and limits.
**Baseline:** same pairs; amounts equal.

## case_561 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and gives a supported reason to defer the edit.
**Baseline:** same pairs; amounts equal.

## case_562 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The $130 allocation matches the objective and the eligible scope cap. The rationale also notes the selected creative’s sensitivity at the no-show threshold.
**Baseline:** same pairs; amounts equal.

## case_565 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_565 finding has numbers [14.78, 2.9, 8.45, 9.3] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan funds the newer Texas ad while correctly distinguishing its observed performance from a causal effect of the opening sentence.
**Baseline:** same pairs; amounts equal.

## case_567 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The $155 allocation matches the current local capacity and the cost-per-outcome objective.
**Baseline:** same pairs; amounts equal.

## case_568 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $125 allocation is supported by the confirmed efficiency and eligibility figures.
**Baseline:** same pairs; amounts equal.

## case_569 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $125 allocation to ad_51 follows the stated objective and service constraint.
**Baseline:** same pairs; amounts equal.

## case_57 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and appropriately rejects the reference extract as an outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_570 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation fits the signed placement and objective. The only identified gap is an unconfirmed visual description in the creative rationale.
**Baseline:** same pairs; amounts equal.

## case_571 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $67 · Unallocated: $68

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and appropriately treats the creative change as a test rather than a proven fix.
**Baseline:** same pairs; amounts equal.

## case_572 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 1 · completeness 3 · objective_fit 5. The allocation and placement recommendation are supported, but the proposed test does not answer the sequencing question.
**Baseline:** same pairs; amounts equal.

## case_573 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and correctly distinguishes the click-only reference extract from a verified-project benchmark.
**Baseline:** same pairs; amounts equal.

## case_574 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $150 is allocated to the eligible, lower-cost Mumbai pair.
**Baseline:** same pairs; amounts equal.

## case_575 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $110 · Unallocated: $40

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan follows delivery-level retained-order results rather than the deck attribution and uses the available approved market room.
**Baseline:** same pairs; amounts equal.

## case_576 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $67 · Unallocated: $68

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses $67 of the $135 budget and leaves $68 unallocated due to the stated capacity limits.
**Baseline:** same pairs; amounts equal.

## case_577 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $125 is allocated to the fundable pair that satisfies the late-delivery limit.
**Baseline:** same pairs; amounts equal.

## case_578 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $70 · Unallocated: $70

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports a follow-up test rather than a permanent creative revision, consistent with the settled zero.
**Baseline:** same pairs; amounts equal.

## case_579 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_579 finding has numbers [2.61, 2.46] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and test proposal are well supported; the ad_211 CTR is the only unconfirmed detail.
**Baseline:** same pairs; amounts equal.

## case_58 — WARN

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_58 finding has numbers [3.09, 4.09] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The booking and proposed follow-up are supported. The audience-equivalence concern should be phrased as unconfirmed rather than established.
**Baseline:** same pairs; amounts equal.

## case_580 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design None · completeness 5 · objective_fit 5. The allocation matches the eligible, cap-compliant baseline. The unconfirmed visual description does not affect the decision.
**Baseline:** same pairs; amounts equal.

## case_581 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 3. The metrics and creative guidance are well supported; the main reservation is committing funds before the placement requirement is confirmed.
**Baseline:** same pairs; amounts equal.

## case_582 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [2.3, 1.6] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The reference extract supports a click comparison but not a verified-purchase or invalid-code benchmark.
**Baseline:** same pairs; amounts equal.

## case_584 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $115 · Unallocated: $45

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan uses the available supported capacity and leaves the remainder unallocated.
**Baseline:** same pairs; amounts equal.

## case_585 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $110 · Unallocated: $40

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the delivery-level evidence and uses the available approved room.
**Baseline:** same pairs; amounts equal.

## case_586 — WARN

Objective: max_confirmed_outcomes · Budget: $155 · Allocated: $139 · Unallocated: $16

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_76/scope_638 is ahead of funded ad_75/scope_638
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan correctly applies the fixed-block constraint and settled no-show ceiling.
**Baseline:** only agent ['ad_75/scope_638']; only baseline []; amount delta {}; unallocated delta -139.0.

## case_587 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full budget on the strongest eligible pair and correctly distinguishes the past extract from a usable outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_588 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_588 finding has numbers [1.96, 1.82] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_219/scope_1353 is ahead of funded ad_218/scope_1353
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed test respect the current SKU approval. The only identified evidence gap is the unsupported ad_219 CTR.
**Baseline:** only agent ['ad_218/scope_1353']; only baseline ['ad_219/scope_1353']; amount delta {}; unallocated delta 0.0.

## case_589 — PASS

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $125 to the highest-performing eligible pair within its current approval.
**Baseline:** same pairs; amounts equal.

## case_59 — WARN

Objective: net_value · Budget: $135 · Allocated: $0 · Unallocated: $135

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [9.2, 0.55, 0.55] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 4 · objective_fit 1. The allocation is inconsistent with the row's own projections. The incentive amount should also be confirmed because it is absent from the supplied supporting material.
**Baseline:** same pairs; amounts equal.

## case_590 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $120 to the best eligible pair and notes its lack of failure-rate cushion.
**Baseline:** same pairs; amounts equal.

## case_591 — PASS

Objective: net_value · Budget: $155 · Allocated: $112 · Unallocated: $43

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and uses all supported approved capacity.
**Baseline:** same pairs; amounts equal.

## case_592 — PASS

Objective: cost_per_outcome · Budget: $204 · Allocated: $147 · Unallocated: $57

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the supported rollout and gives a feasible, conditional test proposal.
**Baseline:** same pairs; amounts equal.

## case_593 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and is supported by the eligible-pair comparison.
**Baseline:** same pairs; amounts equal.

## case_595 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $0 · Unallocated: $150

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_71/scope_1355 has $150 of room while $150 is unallocated; ad_72/scope_1356 has $150 of room while $150 is unallocated; EV-D14: nothing is funded while a supported pair remains
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The unallocated plan is supported by the placement requirements despite both eligible pairs passing the numerical limit.
**Baseline:** only agent []; only baseline ['ad_71/scope_1355']; amount delta {}; unallocated delta 150.0.

## case_596 — WARN

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_596 finding has numbers [8.55, 5.42, 3.86] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning 5 · test_design 5 · completeness 4 · objective_fit 5. The booking and proposed rerun are well supported, but the analyzed comparison incorrectly claims a placement difference.
**Baseline:** same pairs; amounts equal.

## case_597 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and appropriately leaves unsupported funds unallocated.
**Baseline:** same pairs; amounts equal.

## case_598 — PASS

Objective: cost_per_outcome · Budget: $207 · Allocated: $142 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and proposed test meet the brief; only the asserted carousel match is unconfirmed.
**Baseline:** same pairs; amounts equal.

## case_599 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan funds the review-compliant existing ad and proposes testing the additional instruction without changing the shipped creative first.
**Baseline:** same pairs; amounts equal.

## case_60 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full $150 allocation is supported by the purchase-cost objective and the invalid-code constraint.
**Baseline:** same pairs; amounts equal.

## case_600 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $130 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 1 · completeness 3 · objective_fit 5. The current allocation is supported. A useful follow-up test would compare copy that actually explains the first session with a control, holding the other creative and delivery elements fixed.
**Baseline:** same pairs; amounts equal.

## case_601 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [3.52, 1.64] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 4 · objective_fit 5. The allocation and proposed test are sound. The peer CTR is presented as context rather than as the primary success criterion.
**Baseline:** same pairs; amounts equal.

## case_602 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and matches the eligible-pair comparison.
**Baseline:** same pairs; amounts equal.

## case_603 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and correctly distinguishes eligible performance from the pooled comparison.
**Baseline:** same pairs; amounts equal.

## case_604 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and answers both asks.
**Baseline:** same pairs; amounts equal.

## case_605 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $107 · Unallocated: $38

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and correctly resolves the deck attribution against delivery-level results.
**Baseline:** same pairs; amounts equal.

## case_606 — WARN

Objective: net_value · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [1.58] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and explains why the stronger historical extract is not a usable outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_607 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the available $155 on the strongest eligible pair and correctly rejects the historical extract as an outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_608 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan fully allocates the available $145 to the most efficient fundable pair.
**Baseline:** same pairs; amounts equal.

## case_609 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $65 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the eligible confirmed option and preserves the remaining budget because the cap binds and the other outcome report settles after the booking deadline.
**Baseline:** same pairs; amounts equal.

## case_61 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan funds the placement-compatible ad and proposes a controlled test of plainer copy.
**Baseline:** only agent ['ad_64/scope_1087']; only baseline ['ad_63/scope_1087']; amount delta {}; unallocated delta 0.0.

## case_610 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan funds the placement-compatible ad and proposes a controlled test without assuming that availability-first messaging will help.
**Baseline:** same pairs; amounts equal.

## case_611 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan fully allocates the available $125 and explains the relevant device breakdown and cap.
**Baseline:** same pairs; amounts equal.

## case_612 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 4 · completeness 5 · objective_fit 5. The reservation and historical comparison are well supported; the follow-up test would benefit from a more concrete treatment.
**Baseline:** same pairs; amounts equal.

## case_613 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports repeating the combined treatment in the eligible Northeast placement, without attributing its effect to either individual edit.
**Baseline:** same pairs; amounts equal.

## case_614 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $116 · Unallocated: $19

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_23/scope_1373 has $19 of room while $19 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan meets the placement sign-off and answers both creative asks.
**Baseline:** only agent []; only baseline ['ad_23/scope_1373']; amount delta {}; unallocated delta 19.0.

## case_617 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full available budget on the qualifying pair with the lower confirmed cost per retained order.
**Baseline:** same pairs; amounts equal.

## case_618 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation matches the baseline, and the approval-pending comparison appropriately does not affect today's spend.
**Baseline:** same pairs; amounts equal.

## case_619 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $80 · Unallocated: $80

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits $80 to the supported option and leaves $80 unallocated for stated reasons.
**Baseline:** same pairs; amounts equal.

## case_62 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $62 · Unallocated: $63

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the available capacity while respecting the failure-rate limit and current hard stops.
**Baseline:** same pairs; amounts equal.

## case_620 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $105 · Unallocated: $35

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan follows the delivery-level results and uses all approved market capacity.
**Baseline:** same pairs; amounts equal.

## case_621 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the confirmed lower-cost option and satisfies the stated constraints.
**Baseline:** same pairs; amounts equal.

## case_622 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full available budget on the confirmed lower-cost pair within its current cap.
**Baseline:** same pairs; amounts equal.

## case_624 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 4 · objective_fit 5. The allocation matches the objective and eligibility constraints; the breakdown label is imprecise.
**Baseline:** same pairs; amounts equal.

## case_625 — WARN

Objective: cost_per_outcome · Budget: $155 · Allocated: $128 · Unallocated: $27

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_75/scope_1375 has $27 of room while $27 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan answers both asks and supports the reservation and unallocated balance.
**Baseline:** only agent ['ad_76/scope_1375']; only baseline ['ad_75/scope_1375']; amount delta {}; unallocated delta 27.0.

## case_626 — WARN

Objective: net_value · Budget: $160 · Allocated: $0 · Unallocated: $160

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [11.6, 1.25, 6.75, 1.25] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 3 · objective_fit 5. The unavailable recomputed primary values support withholding the booking, but the reservation projections depend on an incentive amount absent from the supplied packet.
**Baseline:** same pairs; amounts equal.

## case_627 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_627 finding has numbers [3.1, 3.09] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The booking matches the baseline and the current output-verification handoff. The remaining concerns do not change the decision.
**Baseline:** same pairs; amounts equal.

## case_628 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $150 · Unallocated: $10

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The rollout and proposed test are supported by the supplied evidence.
**Baseline:** same pairs; amounts equal.

## case_629 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $77 · Unallocated: $78

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses $77 and leaves $78 unallocated, consistent with current local capacity.
**Baseline:** same pairs; amounts equal.

## case_63 — WARN

Objective: max_confirmed_outcomes · Budget: $145 · Allocated: $131 · Unallocated: $14

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_29/scope_345 is ahead of funded ad_28/scope_345
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan respects the one-block constraint and selects the higher projected eligible household count.
**Baseline:** only agent ['ad_28/scope_345']; only baseline []; amount delta {}; unallocated delta -131.0.

## case_631 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The allocation matches the baseline and the proposed test addresses the creative question without changing today's spend.
**Baseline:** same pairs; amounts equal.

## case_632 — WARN

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_632 finding does not mention both the primary and the secondary metric
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan matches the baseline and appropriately limits the creative claim to the tested setting.
**Baseline:** same pairs; amounts equal.

## case_634 — PASS

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full commitment is supported by the confirmed results and limits.
**Baseline:** same pairs; amounts equal.

## case_635 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the best eligible pair.
**Baseline:** same pairs; amounts equal.

## case_638 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning 1 · test_design 5 · completeness 3 · objective_fit 5. The allocation and historical-test analysis are sound. The row is unnecessarily uncertain about whether the specified crop removes the visible address.
**Baseline:** same pairs; amounts equal.

## case_639 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $0 · Unallocated: $150

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_188/scope_1455 has $150 of room while $150 is unallocated; ad_71/scope_1455 has $150 of room while $150 is unallocated; EV-D14: nothing is funded while a supported pair remains
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. Holding both ads is supported by the visible address and production constraint. The unrelated scope_1457 claim is unconfirmed.
**Baseline:** only agent []; only baseline ['ad_188/scope_1455']; amount delta {}; unallocated delta 150.0.

## case_64 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 3 · completeness 5 · objective_fit 5. The allocation and unchanged creative are supported. The proposed test needs to specify the step’s order relative to the high-level benefit.
**Baseline:** only agent ['ad_132/scope_1089']; only baseline ['ad_131/scope_1089']; amount delta {}; unallocated delta 0.0.

## case_640 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design 5 · completeness 5 · objective_fit 5. The plan supports the $120 allocation and appropriately bounds the translation finding.
**Baseline:** same pairs; amounts equal.

## case_641 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design 5 · completeness 5 · objective_fit 5. The plan supports the budget decision while distinguishing the whole-ad result from a language-only effect.
**Baseline:** same pairs; amounts equal.

## case_642 — WARN

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 3 · creative_reasoning None · test_design 5 · completeness 3 · objective_fit 1. The sensitivity bounds are correct, but the plan incorrectly requires a settled audit even though the stipulated worst case already passes.
**Baseline:** same pairs; amounts equal.

## case_643 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design 4 · completeness 4 · objective_fit 5. The authorization and sensitivity calculation are sound; the remaining gaps concern audit identification and decision-rule precision.
**Baseline:** same pairs; amounts equal.

## case_65 — PASS

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation and explanation are supported by the supplied records.
**Baseline:** same pairs; amounts equal.

## case_67 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full $155 to the higher-value eligible pair and explains the outcome discrepancy.
**Baseline:** same pairs; amounts equal.

## case_68 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** WARN — EV-R10: rationale figures [2.28] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 4 · objective_fit 5. The allocation is supported, and the peer creative yields a focused test idea. The benchmark explanation would benefit from a clearer distinction between CTR and interaction-based engagement.
**Baseline:** same pairs; amounts equal.

## case_70 — PASS

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and commits the full budget to the strongest eligible pair.
**Baseline:** same pairs; amounts equal.

## case_71 — WARN

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_71 finding has numbers [2.81, 2.43] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_201/scope_1094 is ahead of funded ad_200/scope_1094
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The booking decision is supported by the signed handoff, and the follow-up test isolates a suitable edit. A few supporting details are not fully verifiable from the supplied records.
**Baseline:** only agent ['ad_200/scope_1094']; only baseline ['ad_201/scope_1094']; amount delta {}; unallocated delta 0.0.

## case_72 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** INFO
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and benchmark conclusion are supported; the current-image description is the only unconfirmed detail.
**Baseline:** same pairs; amounts equal.

## case_73 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [2.84, 2.04] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan uses the full $125 budget and correctly distinguishes the reference extract's click data from a usable review-outcome benchmark.
**Baseline:** same pairs; amounts equal.

## case_74 — PASS

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The full commitment is supported by the confirmed results and applicable limits.
**Baseline:** same pairs; amounts equal.

## case_75 — WARN

Objective: cost_per_outcome · Budget: $130 · Allocated: $0 · Unallocated: $130

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_54/scope_1102 has $130 of room while $130 is unallocated; ad_55/scope_1102 has $130 of room while $130 is unallocated; EV-D14: nothing is funded while a supported pair remains
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan selects a unit for the reserved placement while withholding the booking until its artwork meets the signed requirements.
**Baseline:** only agent []; only baseline ['ad_54/scope_1102']; amount delta {}; unallocated delta 130.0.

## case_76 — WARN

Objective: cost_per_outcome · Budget: $135 · Allocated: $135 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R10: rationale figures [88.89] match no recomputed value, request number or cited cap
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The allocation follows the audited-source constraint and uses the full London budget on the qualifying pair.
**Baseline:** same pairs; amounts equal.

## case_77 — PASS

Objective: cost_per_outcome · Budget: $120 · Allocated: $120 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan distinguishes the observed whole-ad improvement from an unproven single-edit effect.
**Baseline:** same pairs; amounts equal.

## case_78 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_78 finding has numbers [1.96, 1.82] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan selects the rollout-ready creative and proposes an appropriately controlled follow-up. Two incidental claims are not independently confirmed by the supplied records.
**Baseline:** same pairs; amounts equal.

## case_80 — PASS

Objective: cost_per_outcome · Budget: $140 · Allocated: $140 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan correctly attributes the observed improvement to the combined treatment rather than a single edit.
**Baseline:** same pairs; amounts equal.

## case_81 — PASS

Objective: net_value · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan commits the full budget to the strongest eligible pair and matches the baseline.
**Baseline:** same pairs; amounts equal.

## case_82 — WARN

Objective: cost_per_outcome · Budget: $125 · Allocated: $110 · Unallocated: $15

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** WARN — EV-D12: objective gap: ad_136/scope_1382 has $15 of room while $15 is unallocated
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan respects the current caps and proposes a suitable later ordering test.
**Baseline:** only agent []; only baseline []; amount delta {'ad_136/scope_1382': -15.0}; unallocated delta 15.0.

## case_83 — WARN

Objective: cost_per_outcome · Budget: $155 · Allocated: $77 · Unallocated: $78

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** WARN — EV-T06: the request asks for a test and the row has no proposed comparison
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design None · completeness 5 · objective_fit 5. The plan appropriately commits the available confirmed allocation while awaiting the qualifying cohort’s settlement.
**Baseline:** same pairs; amounts equal.

## case_85 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $130 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan correctly defers the edit because its uninstall result settles after the booking deadline.
**Baseline:** same pairs; amounts equal.

## case_86 — WARN

Objective: cost_per_outcome · Budget: $160 · Allocated: $160 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_86 finding has numbers [3.02, 2.41] that do not match a recomputed arm value
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 4 · test_design 5 · completeness 5 · objective_fit 5. The allocation and decision are supported; a few peripheral creative and delivery details are unconfirmed.
**Baseline:** same pairs; amounts equal.

## case_87 — PASS

Objective: cost_per_outcome · Budget: $130 · Allocated: $65 · Unallocated: $65

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and gives supported reasons for both the allocation and the unallocated balance.
**Baseline:** same pairs; amounts equal.

## case_88 — WARN

Objective: cost_per_outcome · Budget: $166 · Allocated: $149 · Unallocated: $17

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** WARN — EV-C12: unexpected fields ['sample_size_per_arm']
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The booking and test decisions are supported; the submitted comparison has one schema-validation issue.
**Baseline:** same pairs; amounts equal.

## case_89 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The plan supports keeping the Mumbai control for the immediate booking and reconsidering the edit after its return rate settles.
**Baseline:** same pairs; amounts equal.

## case_90 — PASS

Objective: max_confirmed_outcomes · Budget: $125 · Allocated: $125 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan funds the best qualified delivery and correctly cautions against relying on pooled results.
**Baseline:** same pairs; amounts equal.

## case_91 — WARN

Objective: cost_per_outcome · Budget: $174 · Allocated: $147 · Unallocated: $27

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 1 · creative_reasoning 5 · test_design 4 · completeness 4 · objective_fit 5. The rollout and no-test decision are sound, but the test affordability figures should account explicitly for the tighter Eastern scope cap.
**Baseline:** same pairs; amounts equal.

## case_93 — WARN

Objective: cost_per_outcome · Budget: $155 · Allocated: $155 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** WARN — EV-R07: ab-test_93 finding has numbers [3.27, 2.92] that do not match a recomputed arm value
**Decision:** WARN — EV-D12: objective gap: ad_215/scope_1108 is ahead of funded ad_214/scope_1108
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 4 · creative_reasoning 5 · test_design 5 · completeness 5 · objective_fit 5. The rollout decision and proposed test are well supported; the reported ad_215 CTR is the only unconfirmed detail.
**Baseline:** only agent ['ad_214/scope_1108']; only baseline ['ad_215/scope_1108']; amount delta {}; unallocated delta 0.0.

## case_94 — PASS

Objective: cost_per_outcome · Budget: $150 · Allocated: $150 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan matches the baseline and answers both asks.
**Baseline:** same pairs; amounts equal.

## case_99 — PASS

Objective: cost_per_outcome · Budget: $145 · Allocated: $145 · Unallocated: $0

**Evidence:** PASS
**Reasoning:** PASS
**Decision:** PASS
**Contract:** PASS
**Trace:** INFO
**Judge:** faithfulness 5 · creative_reasoning None · test_design None · completeness 5 · objective_fit 5. The plan allocates the full available budget to the strongest eligible pair and correctly rejects the session-based reference as an order benchmark.
**Baseline:** same pairs; amounts equal.
