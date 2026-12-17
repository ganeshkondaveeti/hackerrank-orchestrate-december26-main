# Decisions on the open questions (P0)

These are the rules for architecture §21's open questions, plus one new question (Q8) found
while checking them. Both the agent's tools and the evaluator's recomputation implement them,
so a wrong rule would be shared by both. The guard against that is calibration against the
worked plans (evals.md section 16).

Every figure below comes from `code/scripts/check_decisions.py`, which writes
[decision_evidence.md](decision_evidence.md), or from `code/scripts/profile_data.py`, which
writes [data_profile.md](data_profile.md). Re-run both after any dataset change.

"Gold" means `dataset/sample_output.csv`. "Pair" means an `(ad, scope)` pair. "Latest visible
snapshot" means the snapshot with the latest `reported_on <= as_of`.

## Summary

| # | Question | Rule | Confidence |
| --- | --- | --- | --- |
| Q1 | Spend for unsettled cohorts | Primary metrics use spend and outcomes from settled deliveries only | Consistent with gold; never changes a value in this dataset |
| Q2 | Which ad limit applies | Latest `effective_on <= as_of` among limits with `reported_on <= as_of`; ties go to the later `reported_on` | High: 10/10 cited limits, 59/59 allocations |
| Q3 | `remaining_capacity` to spend | Capacity cap = units × the pair's settled spend per outcome; 0 is a hard stop | Medium: one non-zero case, and it is consistent |
| Q4 | Net value | `outcomes × value − spend − outcomes × incentive`; rank by net value per dollar of spend | High: 16/16 entries, plus the ranking in one rationale |
| Q5 | Amounts | Whole dollars, rounded down | High: 59/59 |
| Q6 | Judge cost in the totals | Own line, included in the totals | Decided |
| Q7 | `partial_window` | Only when a stated numeric window is longer than `window_days`; otherwise a settled snapshot is `confirmed` | High for this dataset: 206/206; the rule never fires |
| Q8 | Scope cap per pair or per scope | Shared: allocations across all ads in a scope add up to at most the scope cap | High: one deciding sample, 57/57 consistent |

---

## Q1. Spend for unsettled cohorts

**Rule.** For a pair, `cost_per_outcome`, outcomes per dollar and `net_value` use the spend and
the outcome counts of the deliveries whose latest visible outcome snapshot is confirmed (a
count is present). The status is:

- `confirmed` when at least one delivery is settled
- `pending` when no delivery is settled and at least one latest snapshot is pending
- `unavailable` when there is no visible outcome record at all

If a pair ever mixes settled and unsettled deliveries, the calculator returns the settled
figure, lists the unsettled deliveries and their spend separately, and the trace records a
`mixed_cohort` note.

**Evidence.**

- All 244 gold confirmed `cost_per_outcome` values match under both "all visible spend" and
  "settled spend only". The two rules never differ on a gold entry.
- All 266 gold `spend_usd` fields match settled spend.
- No eligible pair in any sample or scored case mixes statuses: 270 sample and 1,076 scored
  pairs are all-confirmed, and 31 scored pairs are all-pending.
- The rule matches brief wording such as "compare spend and orders from the same cohorts whose
  attribution and fulfillment windows have settled".

**Effect.** None on this dataset. The rule is a guard.

## Q2. Which ad limit applies

**Rule.** Among the limits for a pair with `reported_on <= as_of`, the current one has the
latest `effective_on <= as_of`, and a tie goes to the later `reported_on`. Earlier limits are
superseded even when the current one is lower. A limit reported in time but effective after
`as_of` does not apply today; it is reported as "what would change the plan".

**Evidence.** All 10 ad limits cited by gold are current under this rule. All 59 gold
allocations are within min(budget, scope cap, current ad-limit cap).

**Correction.** edge-case.md §0 and implementation-plan §0 say 184 limits take effect after
`as_of`. That figure counts every limit whose `effective_on` is later than its case's
`as_of`, including the 116 that are also reported after it. The number reported in time but
effective later ("next release") is **68**.

## Q3. `remaining_capacity` to spend

**Rule.**

- When the current limit sets `remaining_capacity`, the capacity cap is
  `remaining_capacity × (settled spend ÷ settled outcomes)` for that pair, rounded down to whole
  dollars.
- The binding cap is the smallest of: the scope's remaining room (Q8), the current ad limit's
  `max_spend_usd`, the capacity cap, and the remaining budget.
- `remaining_capacity = 0` or `max_spend_usd = 0` is a hard stop.
- A pair with a capacity limit but no settled outcomes is not fundable anyway, because its
  primary metric is not confirmed.

**Evidence.**

- Only one capacity limit is both current at its cutoff and non-zero: sample `case_01`, with
  `max_spend_usd` $55, capacity 12 units and scope cap $70. Gold funds exactly $55.
  - Capacity × cost per outcome is 12 × $9 = $108, so the $55 limit binds.
  - Reading capacity as dollars would cap the pair at $12, which contradicts gold.
- The other 17 capacity limits that apply at a scored cutoff are all 0/0 hard stops.

**Confidence.** Medium. The units reading is the only one consistent with gold, but the one
case never makes capacity bind. Scored cases never depend on it either, because every scored
capacity limit is 0.

## Q4. Net value

**Rule.**

- `net_value = outcomes × value − spend − outcomes × incentive`, using settled outcomes and
  settled spend (Q1).
- `value` is `outcome_value_usd`. When that is blank, `value` comes from the per-ad value terms
  in the question, but only terms published and effective by `as_of`. When neither exists, net
  value is `unavailable` and the pair is not funded (EC-REQ-01).
- `incentive` is `incentive_cost_usd`, or 0 when blank.
- Pairs are ranked by **net value per dollar of spend**, highest first. A pair with net value
  of 0 or less is not funded unless the rationale justifies it (`NEGATIVE_NET_VALUE`).

**Evidence.**

- All 16 gold `net_value` entries match the formula. Examples: 19 × $26 − $58 = $436, and
  19 × $42 − $71 = $727.
- One gold rationale ranks by net value per dollar: "$5.39 versus $4.70". That is
  $329 ÷ $61 against $343 ÷ $73, and the Midwest pair, with less total net value, is booked
  first.
- No sample sets `incentive_cost_usd` (10 scored requests do), so the incentive term follows
  architecture §8 and is covered by synthetic fixture `SYN-04`.

## Q5. Amounts

**Rule.** Every allocation is a positive whole number of dollars. When the binding cap or the
remaining budget is fractional, round down. `unallocated_budget_usd = budget_usd − Σ
allocations`, and test costs are not subtracted.

**Evidence.**

- All 59 gold allocations are whole dollars.
- `unallocated_budget_usd` is consistent in all 37 rows.
- The data has no fractional scope caps, ad limits or budgets, so only the capacity cap (Q3)
  can produce a fraction.
- Sample `case_34` has `budget_usd = 0`. Gold returns `[]` with 0 unallocated.

## Q6. Judge cost in the totals

**Rule.** `usage_report.md` shows the judge on its own line and includes it in the overall
totals. Per-request averages divide by the run's request count (500). Response-cache hits are
listed separately as zero-cost calls (evals.md `EV-RUN-06` to `EV-RUN-08`).

## Q7. `partial_window` and the other status labels

**Rule.**

- A secondary snapshot that is settled (numerator present, `settles_on` NULL) is `confirmed`,
  whatever its `window_days`.
- It is `partial_window` only when a numeric window is stated for the metric and `window_days`
  is shorter than that window. "Stated" means a day count in the metric name (for example
  `seven_day_…`) or an explicit number of days tied to the secondary metric in the request or
  brief. In that case `meets_limit` is `null` and the pair is not funded.
- Deliveries with different `window_days` are not pooled.
- For a pair, the secondary is `confirmed` only when every delivery's latest snapshot is
  settled. Any pending snapshot makes it `pending`. No visible record, or a pooled denominator
  of 0, makes it `unavailable`. A measured zero (numerator 0) stays `confirmed` at 0%.

**Evidence.**

- All 206 gold confirmed secondary values match the pooled rate from the latest visible
  snapshots.
- Gold confirms windows of 3 (155 entries), 4 (3), 6 (4) and 7 (44) days. The same metric
  appears with 3 and 6 days, both confirmed, so `window_days` alone does not mean partial.
- All 64 gold pending entries have a pending latest snapshot.
- Gold has no `partial_window` or `unavailable` entries.
- Every snapshot of a metric with a day count in its name has the full window (41 sample and
  96 scored).
- No pair mixes secondary statuses, no pair has mixed windows, and no denominator is 0.
- Questions describe windows only in words ("kept through the return window"), never as a
  number tied to the secondary metric.

**Effect.** The rule never fires on this dataset. It is a guard, covered by `SYN-02`.

## Q8. Is the scope cap per pair or per scope? (new)

**Rule.** `case_scopes.max_spend_usd` caps the **total** allocated to a scope across all ads.
The current ad limit caps a single pair. `check_plan`, the evaluator (`EV-D03`) and the
baseline planner check both.

**Evidence.**

- In sample `case_16`, London's scope cap is $75. Gold funds ad_69 at $30 (its ad limit) and
  ad_70 at $45 in that scope, which totals exactly $75, and leaves $36 unallocated.
- A per-pair cap would have let ad_70 take $75 and use that money. Gold's choice only makes
  sense with a shared cap.
- All 57 funded scopes in gold are within their caps.

---

## Other findings from P0

1. **Metric coverage.** In 37 of 37 gold rows, `decision_metrics_json` lists exactly the
   delivered pairs in eligible scopes (already in architecture §6C and evals.md `EV-R05`).
2. **Extra metric fields.** 266 of 270 gold metric entries also carry `spend_usd` and
   `qualifying_outcomes` at the entry level. They should be added to the output model and to
   evals.md `EV-C12`'s known extra fields.
3. **Block bookings and projections.** 10 scored requests (none in the samples) say "Book at
   most one complete block at its signed amount. No partial blocks." They also define a
   projection: "divide its quoted budget by the historical spend on that ad and multiply by the
   qualifying outcomes from that same delivery. Round the projected count down." This needs:
   - an all-or-nothing block directive
   - a projection calculator that returns status `projected`
   - extraction of the quoted block amounts
4. **Budget of 0.** Sample `case_34` has a $0 budget, so the agent and the validator must accept
   it.
5. **Run commands.** The project lives in `code/`, so commands from the repository root need
   `uv run --project code …`. Without the flag, uv does not find the project. That only works
   today because `main.py` imports no third-party packages yet.
6. **Pooling and definitions (P2).** Only one multi-delivery pair in any request has differing
   `measurement_definition` values (scored case_161): one delivery has none, and the other has
   a note about reconciling its own returns. The calculator treats a missing definition as
   compatible and pools only when the non-null definitions agree (EC-MET-03). The pure
   calculator reproduces all 270 gold metric entries under these rules
   (`tests/test_calc.py::test_every_gold_metric_entry_is_reproduced`).
