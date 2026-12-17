# Edge Cases: Campaign Budget Allocation Agent

This document lists the edge cases the solution must handle. It is a companion to
[architecture.md](architecture.md) and [implementation-plan.md](implementation-plan.md). Each
entry gives:

- **Seen in data:** how often the case occurs in the dataset, measured on the scored requests
  and the SQLite files unless a note says otherwise. "Guard" means the case does not occur in
  the data but the code still protects against it.
- **Expected behavior**
- **Handled in:** the component responsible, using the file names from the architecture
- **Test:** the test that covers it. File names follow the implementation plan, and the phase
  is shown in brackets.

IDs are stable, so tests, traces and evaluator findings can refer to them (for example
`EC-LIM-03`). Section numbers like "§5.2" point to `architecture.md`.

---

## 0. Edge cases measured in the data

| Condition | Count | Section |
| --- | --- | --- |
| Ad limits reported after a scored case's `as_of` (must be hidden) | 116 | Ad limits |
| Ad limits reported in time but taking effect after `as_of` ("next release") | 68 (corrected in P0: the earlier 184 also counted the 116 reported after `as_of`) | Ad limits |
| Scope and ad pairs with more than one limit (provisional, updated, next release) | 194 | Ad limits |
| Ad limits announced in advance (`effective_on > reported_on`) | 68 | Ad limits |
| Ad limits with `max_spend_usd = 0`, and with `remaining_capacity = 0` | 21 / 17 | Ad limits |
| Ad limits that set `remaining_capacity` | 18 (all of them also set `max_spend_usd`) | Ad limits |
| Cases where the eligible scope caps add up to less than the budget | 54 | Allocation |
| Eligible scopes with no cap (`max_spend_usd` NULL) | 80 | Scopes |
| Eligible scopes with a cap of 0 | 20 | Scopes |
| Scope and ad pairs with more than one delivery | 10 | Metrics |
| Distinct outcome `measurement_definition` values | 166 | Metrics |
| Outcome snapshots with `count = 0` (a measured zero) | 40 | Metrics |
| Outcome snapshots pending (`count` NULL, `settles_on` set) | 62 | Cutoff |
| Delivery and event pairs with more than one snapshot | 167 | Cutoff |
| Secondary snapshots with `numerator = 0` (a measured 0%) | 95 | Secondary |
| Secondary snapshots pending | 77 | Secondary |
| Pending secondary results visible at the cutoff: settling on or before the decision deadline / after it | 2 / 10 | Secondary |
| Secondary `window_days` values (2 to 8 days; mostly 3 and 7) | 7 distinct | Secondary |
| Requests using the `>=` operator (quality floors, 75–95%) | 10 | Secondary |
| `net_value` requests with a blank `outcome_value_usd` | 16 of 52 | Request |
| Requests with `incentive_cost_usd` set | 10 | Request |
| Questions containing non-ASCII characters (curly quotes, dashes, emoji) | 78 | Request |
| Longest question | 1,116 characters | Request |
| Scored requests requiring one complete block ("No partial blocks") with a projection | 10 (0 samples) | Request |
| Requests with `budget_usd = 0` | 1 sample | Allocation |
| Funded gold scopes with more than one ad (shared scope cap) | 2 | Allocation |
| Deliveries with no `video_starts` (not video) | 1,252 of 2,155 | Media |
| Deliveries with video segment metrics | 270 | Media |
| Ads with an empty `media_path` (text only) | 8 | Media |
| Ads whose `media_path` holds several images, one per line (carousel) | 6 | Media |
| Ads with NULL copy, and with NULL CTA | 3 / 18 | Media |
| A/B tests: 98, all with 2 arms; up to 2 deliveries per arm | 98 | A/B |
| Peer deliveries (scopes with no `case_id`) | 45 | Peers |
| Scored cases with no eligible scope | 0 (guard) | Scopes |
| Client deliveries dated after `as_of` | 0 (guard) | Cutoff |
| Rows with zero impressions, zero spend, or more clicks than impressions | 0 (guard) | Metrics |

---

## 1. Request and question parsing (EC-REQ)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-REQ-01 | `net_value` request with a blank `outcome_value_usd` | 16 | Value per unit comes from the per-ad `value_terms` extracted from the question. If none can be extracted, net value is `unavailable` for that ad, the ad is not funded, and the rationale says which value term is missing | `understand.py`, `calc_tools.py` | `test_calc.py::net_value_missing_value` [P2], facts snapshot [P4] |
| EC-REQ-02 | Value terms in the question carry `published_on` / `effective_on` dates after `as_of` | Guard (sample `case_36` is right on the boundary) | Term is visible only if published on or before `as_of`. A term effective after `as_of` is not used for today's ranking and is mentioned as "what would change the plan" | `understand.py` visibility check | `test_understand.py::future_terms_dropped` [P4] |
| EC-REQ-03 | Value terms already include returns or credits ("already reflect returns and offer credits") | Seen in samples | Returns and credits are not subtracted again. `RequestFacts.value_terms[].net_of` records what the term already covers | `understand.py`, `calc_tools.py` | Net-value sample rebuild [P0/P8] |
| EC-REQ-04 | `incentive_cost_usd` is set | 10 | Subtracted once per qualifying outcome in `net_value`, or added to cost when the objective is cost-based and the question says so. Ignored when blank, never treated as 0 by accident | `calc_tools.py` | `test_calc.py::incentive` [P2] |
| EC-REQ-05 | The question names a budget that differs from `budget_usd` ("one more $125 block") | Samples | The structured `budget_usd` column wins. If the question's number differs, it is logged in the trace and the judge flags it | `understand.py`, `guardrails.py` | `test_understand.py::budget_conflict` [P4] |
| EC-REQ-06 | The question names a market, ad or comparison that is not in this case | Guard | The name is dropped during extraction checks, the trace says why, and the agent is told it is out of scope | `understand.py` | `test_understand.py::unknown_entity` [P4] |
| EC-REQ-07 | Several asks in one question (allocate, explain a block, find a candidate, compute a shortfall) | Common in samples | Every ask becomes an `Ask` entry. The judge's completeness score checks each one | `understand.py`, `judge.py` | Meta-eval mutation M21 (missing ask) [P7] |
| EC-REQ-08 | Ask needs extra fields: cushion in pp, claims per $100, sensitivity ("if one verified project failed"), a shortfall against a per-arm minimum | Samples `case_05`, `case_21`, `case_25`, `case_637` | The calculator computes the value. The agent reports it in `decision_metrics` or `comparisons` as extra fields and cites the `calc_` ID | `calc_tools.py`, agent prompt | `test_calc.py::cushion_per100_sensitivity` [P2] |
| EC-REQ-09 | Directive to pick a single lead ad ("Which product should lead?") | Samples | At most one ad funded unless the question allows more. `check_plan` flags a breach | `guardrails.py` (`DIRECTIVE_BREACH`) | `test_guardrails.py::single_lead` [P2] |
| EC-REQ-10 | Directive to fill to the signed cap, or to reserve room ("leave room where a booking cap binds") | Samples `case_05`, `case_637` | The agent follows it. The guardrail checks the fill or reserve amounts against the binding cap | `guardrails.py` | `test_guardrails.py::fill_to_cap` [P2] |
| EC-REQ-11 | Non-ASCII text (curly quotes, en and em dashes, emoji, currency symbols) | 78 | Read and written as UTF-8 throughout, with `ensure_ascii=False`. Quotes copied verbatim into evidence and creative references | `store.py`, `csv_writer.py` | `test_contract.py::unicode_roundtrip` [P2] |
| EC-REQ-12 | Long question (up to about 1.1k characters) with several dated facts | Max 1,116 | No truncation. Extraction is checked: every number and date in the question is accounted for | `understand.py` | 95% capture target [P4] |
| EC-REQ-13 | The counting rule in the question narrows the brief's outcome ("first paid order per new customer") | Most samples | `success_event` is the authoritative event, and the counting rule goes into the rationale. If the rule conflicts with the event's `measurement_definition`, the agent notes it and the judge checks it | agent prompt, `judge.py` | Judge rubric [P7] |
| EC-REQ-14 | Wording that includes or excludes the boundary ("treating a result exactly at the floor as a rejection") | Sample `case_25` | Apply the request's operator literally (`>=` includes the boundary) and explain why it differs from the reviewer's reading | `calc_tools.py` (`meets_limit`) | `test_calc.py::at_limit_both_ops` [P2] |
| EC-REQ-15 | "Book at most one complete block at its signed amount. No partial blocks." with a projection rule (block budget ÷ historical spend × outcomes, rounded down) | 10 scored, 0 samples | One block funded at its full signed amount, or none. Projected outcomes come from the calculator with status `projected` and are rounded down. Eligibility still uses the settled historical secondary rate | `understand.py`, `calc_tools.py`, `guardrails.py` (`DIRECTIVE_BREACH`) | `test_guardrails.py::partial_block`, `test_calc.py::block_projection` [P2]; `SYN-13` [P8] |

---

## 2. Cutoff and snapshots (EC-ASOF)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-ASOF-01 | Several snapshots for one `(delivery, event)` | 167 pairs | Use the latest snapshot with `reported_on <= as_of`. Earlier snapshots are visible only on request for trend context | `asof.py` | `test_asof.py::latest_snapshot` [P1] |
| EC-ASOF-02 | The latest visible snapshot is pending (`count` NULL, `settles_on` set) but an earlier one has a count | Check during P0 profiling | Status `pending`. The earlier count is not used as confirmed. It can be reported as `partial_window` only if it is clearly a partial cohort | `asof.py` | `test_asof.py::pending_supersedes` [P1] |
| EC-ASOF-03 | A report published after `as_of` exists | 116 limits; also reports | Not visible to tools, never cited. The evaluator flags any citation of a record reported after the cutoff as `FAIL` | `asof.py`, `checks/evidence.py` | `test_asof.py::future_hidden` [P1]; judge broken-variant check [P7] |
| EC-ASOF-04 | Spend visible but the outcome report arrives after `as_of` | Q1 settled; 0 eligible pairs mix settled and unsettled deliveries | Primary metrics use settled spend and outcomes only. A pair with no settled delivery is `pending` (`unavailable` with no visible record). Unsettled spend is listed separately and never paired with another cohort's outcomes | `calc_tools.py` | Q1 sample rebuild [P0]; `test_calc.py::pending_outcome_cost` [P2] |
| EC-ASOF-05 | A record dated exactly on `as_of` | Common (limits in samples) | Visible: the rule is `<=` | `asof.py` | `test_asof.py::boundary_inclusive` [P1] |
| EC-ASOF-06 | A result settles after `as_of` but before `decision_deadline` | 2 secondary | Still `pending` today and not funded. The agent may say "revisit on <date>", for example a pending candidate the buyer could revisit | agent prompt | Sample `case_13` calibration [P8] |
| EC-ASOF-07 | A result settles after `decision_deadline` | 10 secondary | Cannot change today's booking. The rationale says so (sample `case_01`: "arrives Jun 8, a day late") | agent prompt, `judge.py` | `case_01` calibration [P8] |
| EC-ASOF-08 | A delivery dated after `as_of` | 0 (guard) | Hidden | `asof.py` | `test_asof.py::future_delivery` [P1] |
| EC-ASOF-09 | Dates stored as strings in mixed formats | Guard | Parsed to `date` once in `store.py`. A bad date fails loudly, never silently | `store.py` | `test_store.py::dates` [P1] |

---

## 3. Scopes and eligibility (EC-SCOPE)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-SCOPE-01 | Scope with `eligible = 0` that has strong results | Common | Never funded. It can be reported in `decision_metrics` and the rationale ("explain why that scope cannot get this money", sample `case_29`) | `guardrails.py` (`INELIGIBLE_SCOPE`) | `test_guardrails.py` [P2] |
| EC-SCOPE-02 | Eligible scope with no cap (`max_spend_usd` NULL) | 80 | No scope-level cap. The binding cap becomes the ad limit or the remaining budget | `guardrails.py` | `test_guardrails.py::null_scope_cap` [P2] |
| EC-SCOPE-03 | Eligible scope with a cap of 0 | 20 | Treated as not fundable today. The rationale explains the zero cap | `guardrails.py` | `test_guardrails.py::zero_scope_cap` [P2] |
| EC-SCOPE-04 | Case with no eligible scope | 0 (guard) | Empty allocations, the full budget unallocated, and an explanation | agent prompt, `guardrails.py` | Synthetic test [P2] |
| EC-SCOPE-05 | Scope belongs to another case, including another case in the same campaign | Guard | `INELIGIBLE_SCOPE`. Tools return only scopes for this `case_id` | `asof.py`, `guardrails.py` | `test_guardrails.py::foreign_scope` [P2] |
| EC-SCOPE-06 | Audience language differs from the ad copy language | Language comparisons in samples | Not funded where the copy language does not suit the audience, unless the evidence supports it. A language comparison checks both settings | agent prompt, `inspect_media` / copy check | Calibration [P8] |
| EC-SCOPE-07 | Peer scope rows (`case_id` NULL) | 45 | Never candidates for funding. Used only as peer benchmarks (EC-PEER) | `asof.py` | `test_asof.py::peer_excluded` [P1] |

---

## 4. Ad limits (EC-LIM)

The data follows a three-step pattern for many scope and ad pairs:

1. a **provisional** limit
2. an **updated approval**, effective on or before `as_of`
3. a **next release**, reported on or before `as_of` but effective after `as_of`

Example from the data:

| Limit | Cap | Effective | Reason |
| --- | --- | --- | --- |
| ad-limit_428 | $125 | 12-11 | Provisional |
| ad-limit_429 | $0 | 12-16 | Updated approval |
| ad-limit_430 | $125 | 12-21 | Next release (reported 12-17) |

With `as_of` = 12-17, the limit that applies is ad-limit_429, a hard stop.

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-LIM-01 | Several limits for the same `(scope, ad)` | 194 pairs | The **current** limit is the one with the latest `effective_on` that is on or before `as_of`, among limits with `reported_on <= as_of`. Ties go to the later `reported_on`. Older limits are superseded and not applied | `asof.py::current_limit` | `test_asof.py::limit_supersession` [P1] |
| EC-LIM-02 | Limit reported in time but effective after `as_of` (next release) | 68 | **Does not apply today** (this settles Q2). Reported as "what would change the plan" with its effective date. If it takes effect after the decision deadline too, the agent says it cannot affect this booking | `asof.py`, agent prompt | `test_asof.py::future_effective_not_applied` [P1] |
| EC-LIM-03 | The current limit is `$0` and/or `remaining_capacity = 0` | 21 / 17 | Hard stop (`HARD_STOP`). The reason text is quoted, for example "names the other market's parlour" or "no remaining eligible appointments" | `guardrails.py` | `test_guardrails.py::hard_stop` [P2] |
| EC-LIM-04 | Current limit is lower than the provisional one | Seen | The current limit wins even when it is lower | `asof.py` | Included in EC-LIM-01 test |
| EC-LIM-05 | `remaining_capacity` set alongside `max_spend_usd` | 18 | Binding cap = min(`max_spend_usd`, capacity-implied spend). Q3 settled: capacity cap = units × settled spend per outcome, rounded down. Only one non-zero capacity limit applies at a cutoff (gold funds $55 against a $108 capacity cap), and every scored one is 0/0. The trace records which cap binds | `guardrails.py` | `test_guardrails.py::capacity_cap` [P2]; Q3 decision [P0] |
| EC-LIM-06 | An ad limit is lower than the scope cap, or the reverse | Common | Binding cap = min(scope cap, ad limit, capacity cap, remaining budget). `check_plan` reports which one binds | `guardrails.py` | `test_guardrails.py::binding_cap` [P2] |
| EC-LIM-07 | An ad limit exists for an ad the agent does not fund | Common | No effect. It can still be cited if relevant to the explanation | n/a | n/a |
| EC-LIM-08 | The limit's reason text implies a creative problem (names the wrong market) | Sample `case_17` | The agent links the hard stop to the creative and may suggest an edit (remove the market name) in `creative_recommendations` | agent prompt | Calibration [P8] |

---

## 5. Metrics (EC-MET)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-MET-01 | Confirmed zero outcomes (`count = 0`) | 40 | Outcomes reported as `0` with status `confirmed`. Cost per outcome is `unavailable` (division by zero) with value `null`. Never funded on cost | `calc_tools.py` | `test_calc.py::zero_outcomes` [P2] |
| EC-MET-02 | One scope and ad pair has several deliveries | 10 | Pool spend and outcomes only when the deliveries share `event` and `measurement_definition` and their windows are comparable. Otherwise report each delivery separately and say why pooling is invalid | `calc_tools.py` (pooled flag) | `test_calc.py::pooling_rules` [P2] |
| EC-MET-03 | Deliveries with different `measurement_definition` text for the same event | 166 distinct definitions | Not pooled or compared directly unless the definitions match. The agent mentions the mismatch | `calc_tools.py`, agent prompt | `test_calc.py::definition_mismatch` [P2] |
| EC-MET-04 | A delivery has funnel events but no outcome row for `success_event` | Check in P0 | Primary metric `unavailable`, and the delivery is not funded | `asof.py`, `calc_tools.py` | `test_asof.py::missing_outcome` [P1] |
| EC-MET-05 | Ranking by clicks or CTR disagrees with ranking by qualifying outcomes | The premise of the challenge | Rank only by the client's objective. CTR is diagnostic. The rationale can point out the difference | agent prompt, `judge.py` | Calibration [P8] |
| EC-MET-06 | `max_confirmed_outcomes`: outcomes per dollar differ in scale across scopes | 30 scored | Rank by confirmed outcomes per dollar and fill to caps. Report the expected outcomes for the allocated spend as `projected` only when asked | agent prompt, `calc_tools.py` | Synthetic tests [P8] |
| EC-MET-07 | `net_value` is negative for every candidate | Possible | Fund nothing. The full budget is unallocated and the rationale explains it | agent prompt, `guardrails.py` (`NEGATIVE_NET_VALUE` warning) | Synthetic test [P8] |
| EC-MET-08 | Rounding: 3/25 = 12.0%, 1/30 = 3.333…% | Samples | Full precision internally, 2 decimals in output (3.33). Comparisons with the limit use full precision | `calc_tools.py`, `csv_writer.py` | `test_calc.py::rounding` [P2] |
| EC-MET-09 | Non-video delivery (`video_starts` NULL) | 1,252 | No video metrics. `null` is never treated as 0 | `calc_tools.py` | `test_calc.py::null_video_starts` [P2] |
| EC-MET-10 | Very small samples (for example 1 uninstall in 25) | Common | Still `confirmed`. The agent may mention the small sample, and a test proposal can add the sample size | agent prompt | Judge rubric [P7] |

---

## 6. Secondary limit (EC-SEC)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-SEC-01 | Confirmed `numerator = 0` (rate 0%) | 95 | Value `0` (not null), status `confirmed`. Meets a `<=` limit. Fails a `>=` floor unless the floor is 0 | `calc_tools.py` | `test_calc.py::zero_rate` [P2] |
| EC-SEC-02 | Secondary pending | 77 snapshots | Value `null`, status `pending`, `meets_limit: null`. The pair is not funded | `asof.py`, `guardrails.py` (`SECONDARY_NOT_CONFIRMED`) | `test_guardrails.py` [P2] |
| EC-SEC-03 | `>=` operator (quality floor, for example 80–95% verified) | 10 | `meets_limit = rate >= limit`. Cushion = `rate − limit`. A value exactly at the floor passes | `calc_tools.py` | `test_calc.py::ge_operator` [P2] |
| EC-SEC-04 | Value exactly at the limit (`<=` 10 and the rate is 10.0) | Possible | Passes | `calc_tools.py` | `test_calc.py::at_limit_both_ops` [P2] |
| EC-SEC-05 | Review window shorter than the metric's stated window (for example `window_days = 3` for a seven-day metric) | 7 distinct windows; 0 snapshots shorter than a stated window | Q7 settled: `partial_window` and `meets_limit: null` only when a numeric window is stated (a day count in the metric name, or explicit days in the request or brief) and `window_days` is shorter. Otherwise a settled snapshot is `confirmed` (206/206 gold values) | `asof.py`, `calc_tools.py` | P0 profiling + `test_asof.py::partial_window` [P1] |
| EC-SEC-06 | No secondary report for a delivery | Check in P0 | `unavailable`, `meets_limit: null`, not funded | `asof.py` | `test_asof.py::missing_secondary` [P1] |
| EC-SEC-07 | Primary is better but the secondary fails (video cheaper but uninstalls over the limit) | Sample `case_01` | Not funded. The rationale and comparison finding explain the trade-off | agent prompt, `guardrails.py` (`SECONDARY_FAILS`) | `case_01` [P5/P8] |
| EC-SEC-08 | Secondary denominator differs from the primary cohort (reviewed installs versus orders) | Common | Report the counts behind the rate (`numerator/denominator`) in evidence notes. No cross-metric arithmetic | agent prompt | Judge [P7] |

---

## 7. Allocation and budget (EC-ALLOC)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-ALLOC-01 | The eligible caps add up to less than the budget | 54 cases | Fill to caps. The remainder is unallocated, with the binding caps named in the rationale | `guardrails.py`, agent prompt | `test_guardrails.py::caps_below_budget` [P2] |
| EC-ALLOC-02 | Nothing is fundable (all pending, failing, ineligible or stopped) | 2 of 37 samples | `allocations_json = []`, `unallocated_budget_usd = budget_usd`. The rationale explains what would change the plan | agent prompt | `test_contract.py::empty_allocation` [P2], calibration [P8] |
| EC-ALLOC-03 | Whole-dollar amounts while the cap or remainder is fractional | Guard | Round down to whole dollars. Any fractional remainder goes to `unallocated_budget_usd` | `guardrails.py` (`NON_INTEGER_AMOUNT`) | `test_guardrails.py::integer_amounts` [P2] |
| EC-ALLOC-04 | The same ad funded in two scopes, or two ads in one scope | Samples | Allowed when each pair is supported and capped. Each pair is checked separately, and the total is checked against the budget | `guardrails.py` | `test_guardrails.py::multi_pairs` [P2] |
| EC-ALLOC-05 | Duplicate `(ad, scope)` entries in a plan | Guard | `check_plan` rejects with `DUPLICATE_PAIR` | `guardrails.py` | `test_guardrails.py::duplicate_pair` [P2] |
| EC-ALLOC-06 | `unallocated_budget_usd` should exclude proposed test costs | Problem statement | Computed from rollout allocations only. Test cost lives in `comparisons_json` | `guardrails.py`, `reconcile.py` | `test_guardrails.py::test_cost_not_subtracted` [P2] |
| EC-ALLOC-07 | A peer ad or ineligible ad appears in the plan | Guard | `NOT_CAMPAIGN_AD` | `guardrails.py` | `test_guardrails.py` [P2] |
| EC-ALLOC-08 | The agent leaves money unallocated even though a supported, uncapped candidate remains | Possible | Allowed only with a stated reason, such as a directive, a reserve or a small sample. The evaluator compares with the baseline planner and the judge checks the reason | `baseline.py`, `judge.py` | Baseline difference check [P7] |
| EC-ALLOC-09 | The budget differs from the brief's total or testing allowance | Common (the request budget is the remaining block) | The request's `budget_usd` is the decision budget. The brief's testing allowance bounds `fits_budget` for proposed tests | `guardrails.py`, `calc_tools.py::estimate_test` | `test_estimate_test.py::allowance` [P2] |
| EC-ALLOC-10 | Several ads funded in one capped scope | 2 gold scopes; sample `case_16` decides it | The scope cap is shared: the scope total stays within `max_spend_usd` (Q8). Each pair also stays within its own ad limit | `guardrails.py` (`OVER_SCOPE_CAP`), `checks/decision.py` | `test_guardrails.py::shared_scope_cap` [P2]; mutation M28 [P7] |
| EC-ALLOC-11 | `budget_usd = 0` | 1 sample (`case_34`) | Valid input: no allocations and `unallocated_budget_usd = 0`. Tests can still be proposed | `guardrails.py`, `validator.py` | `test_guardrails.py::zero_budget` [P2] |

---

## 8. A/B comparisons (EC-AB)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-AB-01 | An arm spans several deliveries | Up to 2 per arm | List the deliveries. Pool only when definitions and windows match, and otherwise report each one | `ab_tools.py`, `calc_tools.py` | `test_ab.py::multi_delivery_arm` [P6] |
| EC-AB-02 | Variants differ in more than one element | Possible | `isolates_single_element = false`. The finding compares the full ads and does not credit a single element | `ab_tools.py` (LLM `ab_text`), agent prompt | `test_ab.py::multi_change` [P6] |
| EC-AB-03 | One arm's secondary is pending | Possible | The finding says which result is pending. Today's plan does not depend on it | agent prompt | Judge [P7] |
| EC-AB-04 | A completed test reverses the click-based ranking | Common | The ranking follows qualifying outcomes and the secondary limit. The finding explains the reversal | agent prompt | `case_01` [P8] |
| EC-AB-05 | A test touches a funded scope but the agent did not cite it | Possible | The evaluator flags a missing required source (`WARN`) | `checks/evidence.py` | Meta-eval mutation suite, evals.md §9.2 [P7] |
| EC-AB-06 | A test was reported after `as_of` | Guard | Hidden and not cited | `asof.py` | `test_asof.py::future_ab_hidden` [P1] |
| EC-AB-07 | A language comparison | Problem statement | Check both the copy language and the audience language setting before giving the language credit | agent prompt | Calibration [P8] |
| EC-AB-08 | The arm assignment is not randomized (for example run on different days or regions) | Check `assignment_method` text | The agent notes the weaker design and treats it as a full-ad comparison | `ab_tools.py`, agent prompt | `test_ab.py::non_random` [P6] |

---

## 9. Proposed tests and feasibility (EC-TEST)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-TEST-01 | The request gives per-arm prices and fees | Samples | `estimated_cost_usd` = arms × price + fees. `available_for_test_usd` = budget − rollout. `fits_budget` is included | `calc_tools.py::estimate_test` | `test_estimate_test.py::cost` [P2] |
| EC-TEST-02 | No prices given | Common | No cost or feasibility fields. Leave them out rather than set them to null | `guardrails.py` (`UNEXPECTED_FEASIBILITY`) | `test_guardrails.py` [P2] |
| EC-TEST-03 | A per-arm minimum exceeds what each arm can afford | Sample `case_637` | Report what each arm could afford and the shortfall against the minimum. `fits_budget = false` | `estimate_test` | `test_estimate_test.py::shortfall` [P2] |
| EC-TEST-04 | The request gives a result-needed-by date | Samples | `fits_deadline` = start + delivery days + reporting or settlement days ≤ date. Both delivery and reporting time are included | `estimate_test` | `test_estimate_test.py::deadline` [P2] |
| EC-TEST-05 | No result-needed-by date | Common | `fits_deadline` is left out | `guardrails.py` (`UNEXPECTED_FITS_DEADLINE`) | `test_guardrails.py` [P2] |
| EC-TEST-06 | The rollout uses the whole budget, so the test cannot be paid for | Possible | `available_for_test_usd = 0`, `fits_budget = false`. The test stays a recommendation for later | `estimate_test` | `test_estimate_test.py::zero_available` [P2] |
| EC-TEST-07 | The settlement window is unknown | Possible | Use the brief's attribution window or the metric's `window_days`. The assumption is stated in the comparison | agent prompt, `estimate_test` | Judge [P7] |
| EC-TEST-08 | The proposed test does not answer the client's question | Possible | The judge marks low test-design scores, giving a `WARN` | `judge.py` | Judge rubric [P7] |

---

## 10. Creatives and media (EC-MEDIA)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-MEDIA-01 | Empty `media_path` (text-only ad) | 8 ads | `get_creative` returns `media_type: "text"`. Inspection uses copy and CTA only, and no vision call is made | `creative_tools.py` | `test_creative.py::text_only` [P6] |
| EC-MEDIA-02 | `media_path` holds several images, one per line (carousel) | 6 ads | Split on newlines into an ordered list of cards. Inspect all cards in one vision call labeled `card 1..n`. References cite the card number | `store.py`, `inspector.py` | `test_creative.py::carousel_split` [P6] |
| EC-MEDIA-03 | A media file is missing on disk after splitting | Guard | `media_type: "missing"`, no crash. The agent cannot cite visual details and says so | `creative_tools.py` | `test_creative.py::missing_file` [P6] |
| EC-MEDIA-04 | NULL `ad_copy` or NULL `cta` | 3 / 18 | Reported as `null`, never invented. Copy-based claims are not allowed for that ad | `creative_tools.py`, agent prompt | `test_creative.py::null_copy` [P6] |
| EC-MEDIA-05 | Video segment timestamps are relative to the original video | Problem statement | Timestamps come from `segment_start_ms` / `segment_end_ms` without changes and are formatted `MM:SS` (`00:03–00:04`). Frames are extracted at exactly those offsets | `frames.py`, `inspector.py` | `test_frames.py::offsets` [P6] |
| EC-MEDIA-06 | A requested timestamp falls beyond the video length | Guard | Clamp to the duration minus one frame, and note the clamp | `frames.py` | `test_frames.py::clamp` [P6] |
| EC-MEDIA-07 | The question depends on which part of the video played | Problem statement | Include the window bounds (start and end) in the reference | agent prompt | Judge [P7] |
| EC-MEDIA-08 | Segment engagement points one way, qualifying outcomes another | Possible | Engagement chooses what to test. Funding decisions use qualifying outcomes only | agent prompt | Judge [P7] |
| EC-MEDIA-09 | Audio-dependent claims (voice-over, music) | Possible | Audio is not analyzed. The agent does not claim audio content and says what the frames cannot show | agent prompt | Judge [P7] |
| EC-MEDIA-10 | Several ads share one media file (same image, different copy) | Seen (shared carousel files) | The vision cache is keyed by media path, so the reading is reused. Copy differences are judged from text | `inspector.py` cache | `test_creative.py::shared_media_cache` [P6] |
| EC-MEDIA-11 | Large images or many carousel cards | Possible | Resize to 768 px or less on the long side, and keep the cards in order | `frames.py`, `inspector.py` | `test_creative.py::resize` [P6] |
| EC-MEDIA-12 | A request asks for a new creative | Samples | A brief with scene, headline or copy, and CTA. `ad_variant_id: null`. Cites the creative details and results behind it | agent prompt | Judge [P7] |

---

## 11. Peer ads (EC-PEER)

| ID | Edge case | Seen in data | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- | --- |
| EC-PEER-01 | A peer's goal, audience or measurement window differs from the client's | Sample `case_33` | Not used as a performance benchmark. The agent explains which dimension differs. Ideas from the creative may still inspire a test | `list_peer_ads` comparability fields, agent prompt | Calibration [P8] |
| EC-PEER-02 | A peer ad bundles several incentives (free delivery plus discounts) | Sample `case_33` | Identify the bundled incentive from the copy or image. Explain why it confounds the comparison | `inspect_media`, agent prompt | Calibration [P8] |
| EC-PEER-03 | The plan tries to fund a peer ad | Guard | `NOT_CAMPAIGN_AD` | `guardrails.py` | `test_guardrails.py` [P2] |
| EC-PEER-04 | Archive data is overseas or from another market ("overseas signup report") | Sample `case_29` | Can be cited as context, never as grounds to fund an ineligible scope | agent prompt | Calibration [P8] |

---

## 12. Agent behavior and the LLM layer (EC-AGENT)

| ID | Edge case | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- |
| EC-AGENT-01 | The agent quotes a number with no `calc_` result behind it, or a different number | Reconciliation rejects it and sends a correction. After 2 rounds the row is flagged | `reconcile.py` | Fake-LLM test [P5] |
| EC-AGENT-02 | The agent cites an ID no tool returned (invented) | `UNKNOWN_SOURCE_ID`, then a correction | `guardrails.py`, `reconcile.py` | Fake-LLM test [P5] |
| EC-AGENT-03 | The agent reaches 12 turns without calling `submit_plan` | One final message asks it to submit its best plan that passes the guardrails. If it still does not, a safe row: empty allocations, full budget unallocated, flagged | `agent_loop.py` | Fake-LLM test [P5] |
| EC-AGENT-04 | The agent writes a tool call in plain text instead of a `tool_use` block | Treated as no tool call. The loop asks it to use the tool. Thinking stays on, as Opus 5.5 requires | `agent_loop.py` | Fake-LLM test [P5] |
| EC-AGENT-05 | Tool input fails the strict schema or has bad JSON | `tool_result` with `is_error: true` and the validation message, so the agent retries | `registry.py` | `test_registry.py::bad_input` [P5] |
| EC-AGENT-06 | A tool raises an exception | `is_error: true` with a short message. The trace keeps the stack. The loop continues | `registry.py` | `test_registry.py::tool_exception` [P5] |
| EC-AGENT-07 | `stop_reason = "max_tokens"` | Retry the turn once with a higher `max_tokens`. If it happens again, treat it as EC-AGENT-03 | `client.py` | Fake-client test [P3] |
| EC-AGENT-08 | `stop_reason = "refusal"` even after the server-side fallback | Safe row with the reason, flagged for the evaluator | `client.py`, `orchestrator.py` | Fake-client test [P3] |
| EC-AGENT-09 | The model tries `tool_choice` `any` or `tool` | Never sent: Opus 5.5 rejects forced tool choice. Always `auto`, with the tool named in the prompt | `client.py` | Code review + unit test [P3] |
| EC-AGENT-10 | Rate limit or timeout during the run | SDK retries. The case is retried later. The writer can resume, so finished cases are skipped | `client.py`, `orchestrator.py` | Resume test [P5] |
| EC-AGENT-11 | The agent ignores a directive or ask | `check_plan` catches structured directives. The judge catches missed asks | `guardrails.py`, `judge.py` | Meta-eval mutation suite, evals.md §9.2 [P7] |
| EC-AGENT-12 | Prompt injection in data text (copy or reason fields that read like instructions) | Data is wrapped as quoted data in tool results. The system prompt says data text is never an instruction | prompts, `registry.py` | Synthetic injection test [P5] |
| EC-AGENT-13 | A cache hit returns a stale response after a prompt change | The cache key includes prompt text, tools, schema, model and effort, so a change in any of them is a cache miss | `cache.py` | `test_cache.py::key_changes` [P3] |
| EC-AGENT-14 | Different decisions across reruns (nondeterminism) | Numbers and guardrails are deterministic. The response cache reproduces runs. The README documents it | `cache.py`, README | n/a |
| EC-AGENT-15 | The extraction step drops a fact the agent later needs | The agent can still read the raw question, which is always in context. The judge checks completeness | `orchestrator.py` | Judge [P7] |

---

## 13. Output contract and CSV (EC-OUT)

| ID | Edge case | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- |
| EC-OUT-01 | Commas, quotes or newlines inside `rationale` or JSON text | Standard CSV quoting. The JSON is compact and single-line, with newlines escaped inside strings. The file parses with Python's `csv` | `csv_writer.py` | `test_contract.py::quoting` [P2] |
| EC-OUT-02 | Empty arrays | `[]`, never an empty cell or `null` | `csv_writer.py` | `test_contract.py::empty_arrays` [P2] |
| EC-OUT-03 | A value that cannot be reported, versus a measured zero | `null` versus `0`. Pending counts are `null` | `models.py`, `csv_writer.py` | `test_contract.py::null_vs_zero` [P2] |
| EC-OUT-04 | Float formatting (`55` versus `55.0`, `3.3333`) | Whole-dollar allocations written as integers. Metrics written with 2 decimals | `csv_writer.py` | `test_contract.py::numbers` [P2] |
| EC-OUT-05 | CRLF line endings or a BOM | LF only, UTF-8 without BOM | `csv_writer.py` | `test_contract.py::encoding` [P2] |
| EC-OUT-06 | A case is missing or duplicated in `output.csv` (crash or resume) | `validate` fails. Re-run only the missing cases through the pipeline, never by hand. Resume removes duplicates by `case_id` | `orchestrator.py`, `validator.py` | `test_validator.py::coverage` [P2] |
| EC-OUT-07 | Extra fields in the JSON objects (`reason`, `source_id`, feasibility and sample-size fields, and `spend_usd` / `qualifying_outcomes` on metric entries, which 266 of 270 gold entries carry) | Allowed where the guide says they may be added. Unknown top-level fields are rejected | `models.py` | `test_contract.py::extras` [P2] |
| EC-OUT-08 | A decision-metrics entry for an unfunded pair | Allowed and encouraged when it affected the decision (sample `case_01` lists 4 entries for 2 allocations) | `models.py` | `test_contract.py` [P2] |
| EC-OUT-09 | A proposed comparison has a non-null `comparison_id`, or an analyzed one has no `finding` | Rejected by the validator | `validator.py` | `test_validator.py::comparison_shapes` [P2] |
| EC-OUT-10 | The header has a different order or extra spaces | An exact string match is required | `csv_writer.py`, `validator.py` | `test_contract.py::header` [P2] |

---

## 14. Evaluator (EC-EVAL)

| ID | Edge case | Expected behavior | Handled in | Test |
| --- | --- | --- | --- | --- |
| EC-EVAL-01 | The agent and the evaluator share a bug | The evaluator re-implements the snapshot choice and the metrics in plain SQL, with no imports from `agent/` | `checks/recompute.py` | Import-boundary test [P7] |
| EC-EVAL-02 | A row was produced by the safety net or is a safe fallback row | Verdict is at least `WARN`, with the reason shown | `evaluation/main.py` | Unit test [P7] |
| EC-EVAL-03 | The judge rates a plausible but wrong rationale highly | The deterministic layer overrides: any hard failure means `FAIL` whatever the judge says | `evaluation/main.py` | Meta-eval mutation suite, evals.md §9.2 [P7] |
| EC-EVAL-04 | The judge is too strict on correct gold rows | Calibrate the threshold so the 37 gold rows pass | `judge.py`, `calibrate.py` | Meta-eval gold pass, evals.md §9.1 [P7] |
| EC-EVAL-05 | A scored case has no trace (crash) | `FAIL` with "no trace". The case is re-run before submission | `evaluation/main.py` | Unit test [P7] |
| EC-EVAL-06 | The agent differs from the baseline planner | Not a failure by itself. The judge checks the stated reason | `baseline.py`, `judge.py` | Unit test [P7] |
| EC-EVAL-07 | The usage report mixes runs or leaves out the judge | Usage is filtered by run ID. The judge is on its own line and included in the totals. Per-request averages are divided by the run's request count (500) | `main.py usage-report` | `test_usage_report.py` [P7] |
| EC-EVAL-08 | Response-cache hits make usage look smaller | Cache hits count as zero-cost calls and are listed separately. The submitted usage report must come from the run that produced `output.csv` | `trace.py`, `usage-report` | `test_usage_report.py::cache_hits` [P7] |

---

## 15. Running and operations (EC-RUN)

| ID | Edge case | Expected behavior | Handled in |
| --- | --- | --- | --- |
| EC-RUN-01 | Credentials are missing or have expired | Fail fast before the first case with a clear message (`ant auth login` or `ANTHROPIC_API_KEY`). No partial run starts | `client.py` |
| EC-RUN-02 | Cost per case is above 1.5× the estimate during the first 30 cases | Stop automatically and report. The run can be resumed after the cause is fixed | `orchestrator.py` |
| EC-RUN-03 | The run is interrupted midway | Resume from the CSV and traces already written. Usage stays under one run ID | `orchestrator.py`, `trace.py` |
| EC-RUN-04 | The dataset path is wrong, or a SQLite file is locked | Clear error. Files are opened read-only and never written | `store.py` |
| EC-RUN-05 | Concurrent writes to `output.csv` or the traces | A single writer task (asyncio queue). One trace file per case | `orchestrator.py` |
| EC-RUN-06 | Cache directories grow large | Kept under `code/.cache/` and left out of `code.zip` | packaging |
| EC-RUN-07 | Running on another machine without system ffmpeg | `imageio-ffmpeg` provides the binary. Nothing else to install | `frames.py` |

---

## 16. Submission and compliance (EC-SUB)

| ID | Edge case | Expected behavior | Handled in |
| --- | --- | --- | --- |
| EC-SUB-01 | Dataset IDs or brand names slip into code or prompts | `test_no_hardcoding.py` fails the build | tests |
| EC-SUB-02 | Sample answers leak into the agent (few-shot examples or lookup by case ID) | At most 1 or 2 worked examples with IDs stripped, excluded from calibration. No lookup by ID | prompts, `calibrate.py` |
| EC-SUB-03 | `code.zip` contains `dataset/`, `.venv/`, a cache, `.env` or a nested zip | Staged copy plus a listing check before upload (implementation plan, P10) | packaging |
| EC-SUB-04 | Traces or reports contain secrets | Keys are never logged. A secret scan of `traces/` runs before zipping | `trace.py`, packaging |
| EC-SUB-05 | `output.csv` gets edited by hand after the run | Not allowed. Fixes go into the code, then a re-run | process |
| EC-SUB-06 | `log.txt` is missing a turn or still has a placeholder | Checked before building `chat_transcript.zip` | process |

---

## 17. Changes this implies for the other documents

**Status:** all five changes below have been applied to `architecture.md` (§5.1, §5.2, §9, §13,
§21) and to `implementation-plan.md` (§0, P0, P1, P2, P6, §12).

1. **Q2 is settled** by EC-LIM-01 and EC-LIM-02. The current limit is the one with the latest
   `effective_on <= as_of` among limits with `reported_on <= as_of`. A limit that takes effect
   later does not apply today and is reported as "what would change the plan". This updates
   architecture §5.2 rule 4 and §21 Q2.
2. **Carousel media** (EC-MEDIA-02). `media_path` can list several images, one per line. This
   affects the `DataStore` media loader and the inspector. The architecture said "88 media
   files", but the count is of unique files on disk, including carousel cards.
3. **Text-only ads** (EC-MEDIA-01). An empty `media_path` means a text-only ad. The architecture
   should mention this.
4. **New guardrail codes:**
   - `DIRECTIVE_BREACH`
   - `DUPLICATE_PAIR`
   - `UNEXPECTED_FEASIBILITY`
   - `NEGATIVE_NET_VALUE` (a warning only)

   These join the P2 violation table.
5. **Partial review window** (EC-SEC-05). The rule needs confirming during P0 profiling. Add it
   to the open questions.

### P0 follow-ups (applied)

P0 profiling (`notes/decisions.md`) settled Q1, Q3, Q4 and Q7 and found Q8. These changes have
been applied to `architecture.md`, `implementation-plan.md` and `evals.md`:

1. **Shared scope cap** (EC-ALLOC-10, Q8). `OVER_SCOPE_CAP`, `EV-D03` and the baseline sum
   allocations per scope.
2. **Block bookings** (EC-REQ-15). A `single_block` directive, block quotes, a projection
   calculator with status `projected`, `EV-R12`, mutation M29 and fixture `SYN-13`.
3. **Extra metric fields** (EC-OUT-07). `spend_usd` and `qualifying_outcomes` are allowed.
4. **Correction.** "Next release" limits number 68, not 184 (EC-LIM-02).
5. **$0 budget** (EC-ALLOC-11).
6. **Run commands** use `uv run --project code` from the repository root.
