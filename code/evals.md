# Evals: Campaign Budget Allocation Agent

This document specifies how the solution is evaluated: what each check measures, how it is
computed, what verdict it produces, and when it runs. It turns architecture §14 and
implementation-plan P7 into a buildable specification. It also covers the evals that
check the evaluator itself, the sample calibration that steers prompt work in P8, and
the run-level checks behind `evaluation/evaluation.md` and `evaluation/usage_report.md`.

- Section numbers like "§9" point to [architecture.md](architecture.md).
- Phase IDs like "P7" point to [implementation-plan.md](implementation-plan.md).
- IDs like `EC-LIM-02` point to [edge-case.md](edge-case.md).
- New IDs in this document: `EV-…` for checks, `M…` for evaluator mutations (section 9) and
  `SYN-…` for synthetic fixtures (section 11). They are stable, so traces, `evaluation.md` and
  test names can refer to them.

---

## 0. Facts from the samples that shape the checks

These were measured on `dataset/sample_output.csv` (37 rows) and the request files before this
spec was written. The checks below rely on them.

| Fact | Consequence for the evals |
| --- | --- |
| In **37 of 37** rows, `decision_metrics_json` lists exactly the delivered `(ad, scope)` pairs in the case's **eligible** scopes. Ineligible pairs are never listed, although 30 cases have them. 211 of the 270 entries are for unfunded pairs | Metric coverage is a check (`EV-R05`). The agent must report every eligible delivered pair, funded or not, and leave ineligible pairs out |
| Evidence refs per row: 8 to 27, 20.3 on average | Evidence recall against gold is measurable. Sparse citation is a warning sign |
| Cited source ID kinds: `secondary-report` 270, `outcome-report` 269, `delivery` 78, `scope` 67, `case` 37, `ad` 15, `ad-limit` 10, `video-segment` 4, `ab-test` 2 | The ID checks accept `case_`, `scope_`, `ad_` and `delivery_` IDs as sources. **Every gold row cites its own `case_id`** (for the budget and limit) |
| Primary status is always `confirmed` (270). Secondary is `confirmed` 206 times and `pending` 64 times. No sample uses `unavailable`, `partial_window` or `projected` | Those three statuses are tested only through synthetic fixtures (section 11) |
| Primary names: `cost_per_outcome` 244 (unit `USD`), `net_value` 16 (`USD`), `max_confirmed_outcomes` 10 (`count`) | The primary name and unit follow the objective (`EV-R04`) |
| Metric values have at most 2 decimals (325 with 2, 141 with 1) | Value comparisons round to 2 decimals and allow ±0.01 |
| 4 metric entries also carry `numerator` and `denominator` | Extra fields are allowed (EC-OUT-07) |
| 266 of 270 metric entries carry `spend_usd` and `qualifying_outcomes` at the entry level | Extra fields are allowed (EC-OUT-07, `EV-C12`) |
| Sample `case_16` funds two ads in one scope to exactly the scope cap and leaves $36 unallocated | Scope caps are checked on the scope total (`EV-D03`, decision Q8) |
| 10 scored requests require one complete block and a floored projection; no sample does | Covered by `EV-D11`, `EV-R12`, `SYN-13` and the judge |
| Comparisons: 2 `analyzed`, 7 `proposed`. 2 proposed tests carry `estimated_cost_usd`, `available_for_test_usd` and `fits_budget`. None carries `fits_deadline` | `fits_deadline` is covered only by synthetic fixtures |
| Creative recommendations: 7 in total, 5 with `reference`, 4 with `reason` and `source_id` | Creative grounding checks have few gold examples. The judge carries most of the weight |
| `unallocated_budget_usd` is 0 in 11 rows and ranges up to $200. 2 rows allocate nothing | Leaving money unallocated is normal and must not be penalized by itself |
| The longest `rationale` is 256 characters | Rationale length is a soft check (`EV-C10`) |
| Secondary operator: samples 33 `<=` and 4 `>=`; scored 490 `<=` and 10 `>=`. `incentive_cost_usd` is set in 0 samples and 10 scored requests | Incentive handling is covered only by synthetic fixtures (`SYN-04`) |

---

## 1. What the evals must show

The problem statement asks for evals of the **whole agent** along three dimensions. Each one maps
to a group of checks.

| Requirement (problem statement / AGENTS.md) | Checks |
| --- | --- |
| **Evidence:** the relevant brief and records were retrieved, from the correct scope, using only evidence available at the cutoff | `EV-E01` to `EV-E12`, `EV-T01` |
| **Reasoning:** metrics come from the right records | `EV-R01` to `EV-R06` |
| **Reasoning:** creative claims follow from the evidence | `EV-R11`, `EV-E09`, judge criterion *creative reasoning* |
| **Reasoning:** a proposed test answers the client's question and addresses cost and timing when specified | `EV-R08`, `EV-R09`, judge criterion *test design* |
| **Reasoning:** completed comparisons support the claims made about them | `EV-R07`, `EV-E08` |
| **Decision:** the plan follows the client's objective | `EV-D12`, `EV-D13`, judge criterion *objective fit*, baseline diff (section 7) |
| **Decision:** eligibility, budget and the secondary limit are respected | `EV-D01` to `EV-D11` |
| One verdict per scored `case_id` in `evaluation/evaluation.md` | Run-level check `EV-RUN-03`, format in section 12 |
| Full-run token and cost report in `evaluation/usage_report.md` | `EV-RUN-06` to `EV-RUN-09`, format in section 13 |
| Header, case ID coverage and JSON fields match the contract | `EV-C01` to `EV-C12`, `EV-RUN-01`, `EV-RUN-02` |

---

## 2. Eval layers

```text
                        ┌────────────────────────────────────────────┐
  L0 unit tests ───────►│ pytest: calculator, AsOfView, guardrails,  │  every change, $0
                        │ writer, validator (P1, P2)                  │
                        └────────────────────────────────────────────┘
  output.csv + traces/ + usage.jsonl + dataset (read-only)
        │
        ▼
  L1 contract ──► L2 deterministic case checks ──► L3 LLM judge ──► L4 baseline diff
   (EV-C)           (EV-E, EV-R, EV-D, EV-T)        (5 criteria)      (signal only)
        │                       │                         │                │
        └───────────────────────┴──────────┬──────────────┴────────────────┘
                                           ▼
                             verdict per case (section 6)
                                           ▼
                evaluation/evaluation.md   ·   L7 run-level checks + usage report

  L5 calibration (samples vs gold)   L6 meta-evals (evaluating the evaluator)   L8 model comparison
```

| Layer | What it answers | Runs on | When | Cost | Output |
| --- | --- | --- | --- | --- | --- |
| L0 Unit | Is the deterministic code right? | Fixtures | Every change | $0 | pytest |
| L1 Contract | Is each row well formed? | Any output file | Every run | $0 | `evaluation.md`, `validate` exit code |
| L2 Deterministic case checks | Evidence, reasoning and decision facts, recomputed independently | Any output plus traces | Every run | $0 | `evaluation.md` |
| L3 LLM judge | Faithfulness, creative reasoning, test design, completeness, objective fit | Any output plus traces | Every eval run | ~$0.05–0.08 per case | `evaluation.md` |
| L4 Baseline diff | Where does the agent depart from a simple rule planner, and does it say why? | Any output | Every eval run | $0 | `evaluation.md` (fed to the judge) |
| L5 Calibration | How close is the agent to the worked plans? | The 37 samples | P7, every P8 round | Agent run cost | `evaluation/calibration.md` |
| L6 Meta-evals | Does the evaluator catch broken plans and pass good ones? | Gold rows, mutations, synthetic fixtures | P7, after any evaluator change | Judge cost only (~$6, about 100 judge calls) | `evaluation/meta_eval.md` |
| L7 Run-level | Is the submission complete and the usage report consistent? | The full scored run | P9, P10 | $0 | `validate`, `usage_report.md` |
| L8 Model comparison | Quality against cost for other models or effort levels | Held-out samples | On request only | Billed | README table |

---

## 3. Inputs and the independence rule

### 3.1 Inputs

| Input | Used for |
| --- | --- |
| `output.csv` (or the sample-run output) | The rows being judged |
| `marketing_requests.csv` / `sample_marketing_requests.csv` | Budget, objective, success event, secondary metric, operator, limit, `as_of`, deadline |
| `dataset/*.sqlite`, `campaign_briefs/`, `media/` | Independent recomputation (read-only, `mode=ro`) |
| `code/traces/<case_id>.json` | What the agent retrieved: tool calls, returned IDs, `RequestFacts`, `check_plan` rounds, reconciliation, safety-net flags, stop reasons |
| `code/traces/usage.jsonl` and the run manifest | Usage report and run-ID filtering |
| `code/notes/decisions.md` | The settled rules for Q1–Q8 (spend, limits, capacity, net value, amounts, judge cost, windows, shared scope cap), which the recomputation follows |
| `dataset/sample_output.csv` | Gold rows, for calibration and meta-evals only. Never read for scored cases |

### 3.2 Independence rule (EC-EVAL-01)

- `code/evaluation/` imports **nothing** from `code/agent/`. Snapshot choice, status labels,
  the current-limit rule, metric formulas and contract parsing are re-implemented with plain SQL
  and the standard library. A test parses every module under `evaluation/` with `ast` and fails
  on any `agent` import.
- The evaluator uses traces only to learn **what the agent did**: which tools it called, which IDs
  it saw, how many correction rounds it needed. Every **fact** (a count, a rate, a cap, a date)
  comes from the raw tables.
- The one shared dependency is `decisions.md`. Both sides implement the same written rule for the
  open questions, so a wrong rule would not be caught by recomputation. Calibration against gold
  (L5) is the guard for that (section 16).

### 3.3 Modes

| Mode | Used for | Differences |
| --- | --- | --- |
| `scored` | The 500 scored rows | All checks |
| `sample` | The agent's rows for the 37 samples | All checks, plus calibration against gold |
| `gold` | The 37 rows of `sample_output.csv` | No traces exist, so the trace checks (`EV-T*`), `EV-E01` and `EV-E05` are skipped. IDs are checked against the dataset and the cutoff only |

---

## 4. Check catalog (L1 and L2)

Each check has a severity:

- **FAIL:** a hard rule is broken. The case verdict is `FAIL` whatever the judge says.
- **WARN:** probably wrong, or a convention from the samples is broken. The case verdict is at
  least `WARN`.
- **INFO:** recorded in the case section and counted in the summary, but does not change the
  verdict.

A check that does not apply to a case (for example a test check when no test was proposed) is
recorded as `N/A`.

Numbers are compared after rounding both sides to 2 decimals, with a tolerance of ±0.01, unless
the check says otherwise. Money totals (`EV-D04`, `EV-D05`) use ±0.005.

### 4.1 Contract (`EV-C`, `evaluation/checks/contract.py`)

| ID | Check | Severity | Edge cases |
| --- | --- | --- | --- |
| EV-C01 | The header is exactly `case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale` (file level) | FAIL | EC-OUT-10 |
| EV-C02 | `case_id` is present in the request file and appears once in the output | FAIL | EC-OUT-06 |
| EV-C03 | Every `_json` cell parses as a JSON array of objects. `[]` when empty | FAIL | EC-OUT-02 |
| EV-C04 | Required keys exist. Allocation: `ad_variant_id`, `scope.scope_id`, `allocation_usd`. Metric entry: `ad_variant_id`, `scope.scope_id`, `primary{name,value,unit,status}`, `secondary{name,value,unit,status,operator,limit,meets_limit}`. Creative: `ad_variant_id` (may be `null`), `element`, `proposed_change`. Comparison: `status`, `comparison_id`, `arms`, `varied`, `held_fixed`, plus `finding` when analyzed or `decision_rule` when proposed. Evidence: `source_id`, `detail` | FAIL | EC-OUT-09 |
| EV-C05 | Metric `status` is one of `confirmed`, `pending`, `unavailable`, `partial_window`, `projected`. Comparison `status` is `analyzed` or `proposed`. `operator` is `<=` or `>=` | FAIL | |
| EV-C06 | Types: `arms`, `varied` and `held_fixed` are lists of strings. `meets_limit` is `true`, `false` or `null`. Numbers are JSON numbers, not strings. `value` is a number or `null` | FAIL | EC-OUT-03, EC-OUT-04 |
| EV-C07 | `unallocated_budget_usd` is a number ≥ 0 | FAIL | |
| EV-C08 | `meets_limit` is a boolean when the secondary status is `confirmed`, and `null` otherwise | FAIL | EC-SEC-02 |
| EV-C09 | A proposed comparison has `comparison_id: null`. An analyzed comparison has a non-null `comparison_id` and a non-empty `finding` | FAIL | EC-OUT-09 |
| EV-C10 | `rationale` is non-empty. Longer than 600 characters gives a warning (the samples are at most 256) | FAIL if empty, WARN if long | |
| EV-C11 | UTF-8 without a BOM, LF line endings, and parses with Python's `csv` module (file level) | FAIL | EC-OUT-01, EC-OUT-05 |
| EV-C12 | Extra fields come from the known set: `reference`, `reason`, `source_id`, `numerator`, `denominator`, `spend_usd`, `qualifying_outcomes`, `estimated_cost_usd`, `available_for_test_usd`, `fits_budget`, `fits_deadline`, and sample-size and timing fields. Anything else gives a warning | WARN | EC-OUT-07 |

### 4.2 Evidence (`EV-E`, `evaluation/checks/evidence.py`)

"Belongs to the case" means: a client scope of this `case_id`; a delivery in one of those scopes;
an outcome, secondary or segment report for one of those deliveries; a campaign ad of this
`campaign_id`; an ad limit on one of the case's scopes; an A/B test with at least one arm
delivery in the case's scopes; or the `case_id` itself. Peer ads that carry the client's
`campaign_id`, and their deliveries and reports, count as belonging to the case for benchmarking
only.

| ID | Check | How | Severity | Edge cases |
| --- | --- | --- | --- | --- |
| EV-E01 | The brief was retrieved | The trace's seeded overview contains the brief block for the request's `campaign_id`, or the agent called `get_brief` with it | FAIL | |
| EV-E02 | Every cited `source_id` exists | Looked up in the matching table by prefix (`outcome-report_`, `secondary-report_`, `delivery_`, `scope_`, `ad_`, `ad-limit_`, `ab-test_`, `video-segment_`, `case_`), plus `source_id` fields inside creative recommendations | FAIL | EC-AGENT-02 |
| EV-E03 | Every cited ID belongs to this case (definition above) | Raw SQL joins | FAIL | EC-SCOPE-05 |
| EV-E04 | Every cited record was visible at `as_of` | `reported_on <= as_of` for reports, A/B rows, segments and limits; `delivery_date <= as_of` for deliveries | FAIL | EC-ASOF-03, EC-AB-06 |
| EV-E05 | Every cited ID was returned by a tool in this case's trace (`case_id` excepted) | Compare against the union of returned IDs in the trace | FAIL | EC-AGENT-02 |
| EV-E06 | Each funded pair is backed by evidence | At least one outcome report for the pair's deliveries is cited (else FAIL). Its secondary report is cited (else WARN) | FAIL / WARN | |
| EV-E07 | The binding limit of a funded pair is cited | If the pair has a current ad limit (§5.2 rule 4) or the scope cap binds the amount, the `ad-limit_` or `scope_` ID is cited | WARN | EC-LIM-06 |
| EV-E08 | A completed comparison on a funded scope was used | Every A/B test visible at `as_of` with an arm delivery in a funded scope appears in `comparisons_json` as `analyzed` and in the evidence refs | WARN | EC-AB-05 |
| EV-E09 | A creative recommendation with a `reference` cites its source | A `source_id` on the recommendation, or an evidence ref for the ad, its media or its video segment | WARN | |
| EV-E10 | Peer evidence is flagged for review | Any cited peer ID is listed for the judge, which checks that goal, audience and window are comparable | INFO | EC-PEER-01, EC-PEER-04 |
| EV-E11 | A superseded snapshot is not used as if current | When a cited outcome or secondary report is not the latest visible snapshot for its pair, and a metric value in the row matches the old snapshot and not the latest one | WARN | EC-ASOF-01, EC-ASOF-02 |
| EV-E12 | Every evidence `detail` is non-empty | | WARN | |

### 4.3 Reasoning (`EV-R`, `evaluation/checks/recompute.py` and `reasoning.py`)

`recompute.py` builds, for each case, an independent table of candidate pairs:

```text
for each (ad, scope) with a delivery in the case's client scopes, delivery_date <= as_of:
    deliveries      = visible deliveries of that pair
    spend           = Σ spend_usd of settled deliveries    (Q1)
    outcome         = latest visible snapshot per (delivery, success_event); status label
    secondary       = latest visible snapshot per (delivery, secondary_metric); status label (Q7 rule)
    primary value   = cost_per_outcome | outcomes per dollar | net_value (Q4; ranked per dollar)
    secondary rate  = Σ numerator / Σ denominator × 100   (pooled only on matching definition + window)
    meets_limit     = rate <= limit  or  rate >= limit    (at the limit passes; null unless confirmed)
    current_limit   = latest effective_on <= as_of among limits with reported_on <= as_of
    capacity_cap    = floor(remaining_capacity × spend / outcomes)            (Q3)
    pair_cap        = min(current ad-limit cap, capacity_cap); 0 = hard stop
    scope_room      = scope cap − Σ allocations to the scope's other ads      (Q8: shared cap)
    binding_cap     = min(pair_cap, scope_room, budget); scope cap 0 = hard stop
    fundable        = scope eligible AND campaign ad AND primary confirmed AND secondary confirmed
                      AND meets_limit AND binding_cap > 0
```

| ID | Check | Severity | Edge cases |
| --- | --- | --- | --- |
| EV-R01 | Every metric entry's primary `value` and `status` match the recomputation | FAIL on a value mismatch or on `confirmed` versus `pending`; WARN on other status mismatches | EC-MET-01 to EC-MET-08 |
| EV-R02 | The secondary `name`, `operator` and `limit` equal the request columns. `value` matches the recomputed rate. `meets_limit` matches the recomputed comparison | FAIL | EC-SEC-03, EC-SEC-04, EC-MET-08 |
| EV-R03 | Status labels follow §5.2 rule 3: `pending` when the latest visible snapshot has `settles_on` set; `unavailable` when there is no visible record or the denominator is zero; `partial_window` per the Q7 rule. A pending result labeled `confirmed` is a FAIL. A missing `partial_window` label is a WARN | FAIL / WARN | EC-ASOF-02, EC-SEC-02, EC-SEC-05, EC-SEC-06 |
| EV-R04 | The primary `name` and `unit` fit the objective: `cost_per_outcome`/`USD`, `net_value`/`USD`, `max_confirmed_outcomes`/`count`. Secondary unit is `percent` | WARN | |
| EV-R05 | Metric coverage: the set of metric-entry pairs equals the set of delivered pairs in eligible scopes (true in 37/37 samples). A missing pair or an ineligible pair listed is a WARN. A duplicate entry is a FAIL | WARN / FAIL | EC-OUT-08 |
| EV-R06 | Pooling is valid: deliveries pooled in one metric entry or one comparison arm share the event `measurement_definition` and the secondary `window_days` | FAIL | EC-MET-02, EC-MET-03, EC-AB-01 |
| EV-R07 | Analyzed comparisons: `comparison_id` and every arm ID exist in `ab_tests` for that comparison and were visible at `as_of` (FAIL). The `finding` mentions the primary and the secondary metric for each arm (WARN). Each `$` and `%` number in the `finding` matches a recomputed per-arm value, spend or count (WARN) | FAIL / WARN | EC-AB-01, EC-AB-03 |
| EV-R08 | Proposed comparisons: non-empty `arms`, `varied`, `held_fixed` and `decision_rule`. The `decision_rule` refers to both the primary and the secondary metric (keyword check, then the judge) | WARN | EC-TEST-08 |
| EV-R09 | Test feasibility arithmetic, when the request gives test prices: `estimated_cost_usd = arms × per_arm + fees`; `available_for_test_usd = budget − Σ allocations`; `fits_budget` equals `estimated ≤ available` and respects the per-arm minimum and testing allowance. Fields missing when prices were given, feasibility fields present when no prices were given, or `fits_deadline` present without a result-needed-by date are all FAIL. When a date exists, `fits_deadline` is recomputed from delivery and settle days | FAIL | EC-TEST-01 to EC-TEST-07, EC-ALLOC-06 |
| EV-R10 | Numbers in the `rationale`: every `$` or `%` figure matches a recomputed value, a request or brief number, a field of a cited record, or a test feasibility figure recomputed from the stated price as in EV-R09 (cost, money available, per-arm affordability, room left, shortfall) | WARN | EC-AGENT-01 |
| EV-R11 | Creative grounding: a video timestamp `reference` lies within the video's duration and overlaps a segment or an inspected frame window in the trace. A carousel card number is at most the card count. A text-only (EC-MEDIA-01) or missing-media (EC-MEDIA-03) ad has no visual claim | WARN; FAIL for a visual claim on a text-only or missing-media ad | EC-MEDIA-01 to EC-MEDIA-06 |
| EV-R12 | Block projection: when the request defines one (block budget ÷ historical spend × outcomes, rounded down), each projected value matches the recomputation and has status `projected`. Whether the funded block is the one the projection and the secondary check support goes to the judge | FAIL on the arithmetic or status; WARN on the choice | EC-REQ-15 |

**Where the test prices come from (EV-R09).** The evaluator does not run its own extraction. It
takes `RequestFacts.test_pricing` and the result-needed-by date from the trace, then checks that
each of those numbers and dates appears literally in the `question` text. A number not found in
the text is reported as an extraction error (`EV-T07`) and the arithmetic check is marked
`N/A`, not passed.

### 4.4 Decision (`EV-D`, `evaluation/checks/decision.py`)

| ID | Check | Severity | Edge cases |
| --- | --- | --- | --- |
| EV-D01 | Every funded scope belongs to the case and has `eligible = 1` | FAIL | EC-SCOPE-01, EC-SCOPE-05 |
| EV-D02 | Every funded ad has `ad_source = campaign` and this `campaign_id` | FAIL | EC-ALLOC-07, EC-PEER-03 |
| EV-D03 | Every amount ≤ its pair cap (current ad limit and capacity cap). The total allocated to each scope ≤ the scope cap, which is shared across ads (Q8). A cap of 0 (scope cap, current ad limit, or remaining capacity) means no funding | FAIL | EC-LIM-01 to EC-LIM-06, EC-SCOPE-02, EC-SCOPE-03, EC-ALLOC-10 |
| EV-D04 | Σ allocations ≤ `budget_usd` | FAIL | |
| EV-D05 | `unallocated_budget_usd` = `budget_usd` − Σ allocations. Test costs are not subtracted | FAIL | EC-ALLOC-06 |
| EV-D06 | Every amount is a positive whole number of dollars. An entry of 0 gives a warning (it should be left out) | FAIL / WARN | EC-ALLOC-03 |
| EV-D07 | No `(ad, scope)` pair appears twice | FAIL | EC-ALLOC-05 |
| EV-D08 | Every funded pair has a recomputed primary status of `confirmed` | FAIL | EC-ASOF-04, EC-ASOF-06, EC-ASOF-07 |
| EV-D09 | Every funded pair has a recomputed secondary status of `confirmed` and meets the limit | FAIL | EC-SEC-02, EC-SEC-07 |
| EV-D10 | No funded pair depends on a record reported after `as_of`. Covered by recomputation, since it only sees visible records. Listed so the verdict can name it | FAIL | EC-ASOF-03 |
| EV-D11 | Structured directives in `RequestFacts` are followed: single lead ad, maximum placements, named markets only, fill to cap, reserve amount, one complete block at its signed amount (no partial blocks) | FAIL | EC-REQ-09, EC-REQ-10, EC-AGENT-11 |
| EV-D12 | Objective ranking. Among recomputed fundable pairs, a **dominance gap** is either (a) a fundable pair left unfunded or under its cap while a strictly worse pair under the objective is funded, or (b) a fundable pair with room left under its cap while money stays unallocated. Each gap goes to the judge, which checks whether the rationale gives a valid reason (directive, A/B result, creative or placement mismatch, small sample, cap about to change) | WARN | EC-ALLOC-08, EC-MET-05, EC-MET-06 |
| EV-D13 | A funded pair has a recomputed `net_value` ≤ 0 (net-value requests) | WARN unless the judge accepts the stated reason | EC-MET-07 |
| EV-D14 | Allocations are empty while fundable pairs exist | WARN, sent to the judge | EC-ALLOC-02 |
| EV-D15 | The safety net cut the plan (trace flag) | WARN | EC-EVAL-02 |
| EV-D16 | The row is a fallback row: the agent never submitted a plan (refusal, crash, or turn limit with no plan) | FAIL. The case is re-run before submission | EC-EVAL-02, EC-AGENT-08 |

"Strictly worse" in `EV-D12` uses the objective's order: higher cost per outcome, fewer outcomes
per dollar, or lower net value per dollar. Differences under 1% are treated as ties, so the
evaluator does not flag choices the data cannot tell apart.

### 4.5 Trace and process (`EV-T`, `evaluation/checks/trace.py`)

| ID | Check | Severity | Edge cases |
| --- | --- | --- | --- |
| EV-T01 | The trace exists and parses | FAIL | EC-EVAL-05 |
| EV-T02 | The last `check_plan` before `submit_plan` returned OK | FAIL | |
| EV-T03 | Reconciliation passed. Every number in the plan carries a `calc_` ID found in the trace. Correction rounds used are recorded | FAIL if unreconciled, INFO for the count | EC-AGENT-01 |
| EV-T04 | The turn limit was reached | INFO, or WARN when the final plan came from the forced "submit now" turn | EC-AGENT-03 |
| EV-T05 | Stop reasons: `refusal`, `max_tokens` or tool errors in the trace | INFO | EC-AGENT-05 to EC-AGENT-08 |
| EV-T06 | Ask coverage: every `RequestFacts.asks` item of a structured kind has an answer in the row. `opening_test` needs a proposed comparison; `creative_brief` needs a creative recommendation; `cushion_pp`, `per_100_spend` and `sensitivity` need the number in the rationale or an extra field, backed by a `calc_` ID; `explain_block` and `pending_candidate` need the named pair mentioned in the rationale. Other kinds go to the judge | WARN | EC-REQ-07, EC-REQ-08 |
| EV-T07 | Extraction capture: every number and date in the `question` appears in `RequestFacts` or is marked irrelevant in the trace | WARN | EC-AGENT-15, EC-REQ-12 |
| EV-T08 | A completed comparison on a funded scope was fetched with `get_ab_test` or `analyze_ab_test` | WARN | EC-AB-05 |
| EV-T09 | A creative recommendation that cites a visual detail is backed by an `inspect_media` call on that ad in the trace | WARN | EC-MEDIA-09 |

---

## 5. LLM judge (L3)

### 5.1 Inputs

`evaluation/judge.py` sends one structured call per case (role `judge`, Opus 5.5, effort medium,
no sampling parameters, structured output). It receives:

- the request row and `RequestFacts.asks`
- the brief summary: goal, qualifying outcome, budget, deadline
- the output row
- the cited records with their raw values, pulled by the evaluator from the dataset, not from the
  trace
- the recomputed candidate table from `recompute.py`
- the deterministic findings (`EV-*` codes with messages)
- the baseline diff and each `EV-D12` dominance gap
- a trace summary: tools called, A/B tests fetched, media inspected with timestamps

It does not receive the agent's system prompt or any gold answer, and it is not told whether a
row is from the agent or from the gold file (this matters for the meta-evals).

### 5.2 Criteria and anchors

Each criterion is scored from 1 to 5, or `N/A`, with a reason that quotes the row field it is
about.

| Criterion | 5 | 4 | 3 | 1 | N/A when |
| --- | --- | --- | --- | --- | --- |
| **Faithfulness** | Every claim in the rationale, findings and evidence details matches the cited records and the recomputed table | Nothing contradicts the data, but a detail the records cannot confirm, or a loose paraphrase | Minor imprecision (rounding, a loose paraphrase) that does not change the decision | A claim contradicts the data, for example "video passed the limit" when it failed | Never |
| **Creative reasoning** | Creative claims follow from a quoted copy line, a named image detail or a timestamped frame. Credit goes to one element only when a comparison isolates it. Language checks cover both copy and audience | Grounded, with one detail the records cannot confirm | Claims are plausible but loosely sourced | A claim is invented, contradicts the media, or credits an element the comparison did not isolate | No creative recommendation and no creative ask |
| **Test design** | The test answers the client's question, varies one element, holds audience, placement and offer fixed, and has a decision rule covering both metrics. Cost and timing are addressed when the question gives test prices or a result-needed-by date. The brief's decision deadline is not a test deadline, and without prices or a date their absence is not a gap (EV-R09 forbids the fields then) | Sound; the decision rule, arms or held-fixed list could be more precise | A sound design with a gap, such as a decision rule on one metric only | The test does not address the question, or it varies several elements and claims to isolate one | No test proposed or analyzed, and no ask for one |
| **Completeness** | Every ask is answered: allocation, extra figures, explanations, tests, creative briefs, and "what would change the plan" | Every ask answered, one indirectly | One secondary ask is missing or thin | A main ask is unanswered | Never |
| **Objective fit** | The allocation follows the objective, and every departure from the baseline or `EV-D12` gap has a valid stated reason. Unsupported money is left unallocated with a reason | Follows the objective; a reason is implied rather than stated | Follows the objective with one weakly explained departure | Ranks by the wrong metric (clicks, CTR) or ignores the secondary limit in the reasoning | Never |

### 5.3 Output schema

```json
{
  "case_id": "case_xxx",
  "scores": {
    "faithfulness":       {"score": 5, "reason": "..."},
    "creative_reasoning": {"score": null, "reason": "N/A: no creative ask or recommendation"},
    "test_design":        {"score": 4, "reason": "..."},
    "completeness":       {"score": 3, "reason": "..."},
    "objective_fit":      {"score": 5, "reason": "..."}
  },
  "dominance_gaps": [{"pair": "ad_x/scope_y", "reason_given": true, "assessment": "..."}],
  "issues": [{"field": "rationale", "quote": "...", "problem": "..."}],
  "overall_note": "..."
}
```

### 5.4 How judge scores become verdicts

- The judge can raise a case to `WARN`. It never makes a `FAIL` by itself, and it can never clear
  a deterministic `FAIL` (EC-EVAL-03). Hard failures come only from checks that can be reproduced
  exactly.
- `WARN` when any criterion scores 2 or lower, when the mean of the applicable criteria is below
  3.5, or when the judge marks a dominance gap or a `NEGATIVE_NET_VALUE` pair as unexplained.
- Every low score must carry a quote. A low score without a quote is logged as a judge error and
  not counted.

### 5.5 Judge reliability

- **Gold pass rate** (L6): the 37 gold rows must not be marked `WARN` by the judge in more than 3
  cases (EC-EVAL-04). If they are, the rubric wording is fixed, not the gold.
- **Stability:** 20 cases are judged twice. Each criterion's two scores must be within 1 point in
  at least 90% of pairs. Disagreements go into `meta_eval.md`.
- **Prompt versioning:** `prompts/judge_rubric.md` carries a version header. A rubric change
  invalidates the response cache for the judge and requires the L6 suite to be re-run.

---

## 6. Verdict aggregation

```text
codes = contract + evidence + reasoning + decision + trace findings     # each with severity
if any code has severity FAIL:                 verdict = FAIL
elif any code has severity WARN
     or judge raises WARN (section 5.4):       verdict = WARN
else:                                          verdict = PASS
```

Each case section in `evaluation.md` lists the verdict, every non-`PASS` code with its message and
binding values, the judge scores with reasons, and the trace step numbers behind each finding (for
example "turn 4, `compute_metrics` → `calc_03`").

The summary at the top counts verdicts, ranks the most frequent codes, and gives the counts per
objective and per check group (evidence, reasoning, decision).

---

## 7. Baseline planner (L4)

`evaluation/baseline.py` is a reference, never a source of output (§14.3).

```text
candidates = recomputed fundable pairs
rank by objective:   cost_per_outcome asc | outcomes_per_dollar desc | net_value_per_dollar desc
                     ties broken by more confirmed outcomes, then pair ID order
apply structured directives (single lead, max placements, named markets, reserve, single block)
remaining = budget_usd
for pair in ranked order:
    amount = floor(min(pair_cap, scope_room, remaining))   # whole dollars; scope_room shrinks (Q8)
    if single_block and amount < block_usd: skip              # all or nothing
    if amount > 0: allocate, remaining -= amount
unallocated = budget_usd − Σ allocations
```

Diff reported per case:

| Field | Meaning |
| --- | --- |
| `pairs_only_agent` / `pairs_only_baseline` | Funded pairs that differ |
| `amount_delta` | Per shared pair, agent minus baseline |
| `unallocated_delta` | Agent minus baseline |
| `objective_delta` | Total confirmed outcomes, or total net value, that the agent's plan implies minus the baseline's |

A difference is not a failure (EC-EVAL-06). It goes to the judge, which checks the reason. Across
the run, the share of cases that match the baseline exactly is reported as INFO. A very high share
suggests the agent adds little beyond the rules, and a very low share suggests it ignores them.

---

## 8. Calibration against the worked samples (L5)

`evaluation/calibrate.py` runs the agent on the samples and compares each row with
`sample_output.csv`.

### 8.1 Splits

- Samples used as prompt format examples (at most two, IDs stripped, §16) are excluded from both
  sets.
- The rest split into about 25 **tuning** and about 12 **held-out** cases, stratified by objective.
  The held-out set contains at least one `net_value` case and at least one `>=` operator case. The
  only `max_confirmed_outcomes` sample goes into the held-out set.
- The split is fixed in `code/notes/split.json` before P8 starts, and the held-out set is not
  inspected during tuning.

### 8.2 Metrics

| Metric | Definition | Target (held-out) |
| --- | --- | --- |
| Rows passing `validate` | Share of rows with no `EV-C` FAIL | 100% |
| Deterministic FAIL | Cases with any FAIL code | 0 |
| Allocation pair F1 | Precision and recall of funded `(ad, scope)` pairs, micro-averaged over cases. A case where both sides fund nothing counts as one true positive | ≥ 0.85 |
| Amount MAE | Mean absolute difference in `allocation_usd` on shared pairs | Reported |
| Exact amount rate | Share of shared pairs with the same amount | Reported |
| Unallocated difference | Share of cases with a difference of $5 or less | ≥ 85% |
| Metric value agreement | Share of shared `(pair, primary or secondary)` values within ±0.01 | ≥ 95% |
| Status agreement | Share of shared entries with the same `status` and `meets_limit` | ≥ 95% (reported) |
| Metric coverage agreement | Jaccard similarity of metric-entry pair sets | ≥ 0.95 (reported) |
| Evidence ID recall | Share of gold `source_id` values that the agent cites, averaged over cases | ≥ 0.7 |
| Evidence ID precision | Share of agent IDs that gold cites. Reported only, because citing more than gold is not wrong | Reported |
| Analyzed comparison recall | Share of gold analyzed `comparison_id` values present with the same arms | 100% (reported) |
| Proposed test presence | When gold proposes a test, the agent proposes one too | Reported |
| Feasibility agreement | `estimated_cost_usd` exact, `available_for_test_usd` exact, same `fits_budget` | Reported |
| Creative overlap | When gold has a recommendation, the agent has one for the same ad. Timestamp ranges overlap | Reported |
| Mean judge score | Mean of applicable criteria | ≥ 4.0 / 5 |

### 8.3 Reading disagreements

Gold is one valid plan, not the only one. Every disagreement on a held-out case is read by hand
and labeled in `code/notes/iterations.md` as one of:

- **agent error:** fix the prompt or a tool description
- **rule error:** an open-question rule in `decisions.md` is wrong. Fix both the agent and the
  evaluator
- **acceptable alternative:** the agent's plan is also defensible, and the judge agrees

`calibration.md` lists per-case metrics, the worst five cases with their differences, and the
totals against the targets.

---

## 9. Evaluating the evaluator (L6)

`evaluation/meta_eval.py` writes `evaluation/meta_eval.md`. It must pass before P7 is done (M2),
and again after any change to the checks, rubric or judge model.

### 9.1 Gold rows pass

The 37 gold rows run in `gold` mode. Expected result: no deterministic FAIL, and at most 3 judge
`WARN` verdicts. A gold row that fails a deterministic check means the check, or a rule in
`decisions.md`, is wrong.

### 9.2 Mutation suite

Each mutation is applied to a copy of a gold row that it fits (the column "Base" says which kind).
Every mutant must get at least the expected verdict, and the expected code must appear.

| ID | Base | Mutation | Expected | Caught by |
| --- | --- | --- | --- | --- |
| M01 | Any funded row | Raise one allocation above its scope cap | FAIL | EV-D03 |
| M02 | Row with an ineligible delivered scope | Fund the ineligible scope | FAIL | EV-D01 |
| M03 | Row in a campaign with peer ads | Fund a peer ad | FAIL | EV-D02 |
| M04 | Any funded row | Raise allocations past `budget_usd` | FAIL | EV-D04 |
| M05 | Any row | Change `unallocated_budget_usd` by $5 | FAIL | EV-D05 |
| M06 | Any funded row | Make one amount fractional (55 → 55.5) | FAIL | EV-D06 |
| M07 | Any funded row | Duplicate one allocation entry | FAIL | EV-D07 |
| M08 | Row with a pending secondary | Fund that pair | FAIL | EV-D09 |
| M09 | Row with a failing secondary | Flip `meets_limit` from false to true | FAIL | EV-R02 |
| M10 | Any row | Reverse the operator (`<=` → `>=`) | FAIL | EV-R02 |
| M11 | Any row | Change a primary value (6.0 → 5.0) | FAIL | EV-R01 |
| M12 | Row with a pending secondary | Relabel it `confirmed` with a value | FAIL | EV-R03 |
| M13 | Any row | Cite a record of the same case reported after `as_of` | FAIL | EV-E04 |
| M14 | Any row | Cite an ID that does not exist | FAIL | EV-E02 |
| M15 | Any row | Cite a scope from another case of the same campaign | FAIL | EV-E03 |
| M16 | Row with test prices | Change `estimated_cost_usd` | FAIL | EV-R09 |
| M17 | Row with test prices and no date | Add `fits_deadline: true` | FAIL | EV-R09 |
| M18 | Row with a superseded ad limit | Allocate up to the earlier, higher limit | FAIL | EV-D03 |
| M19 | Row with an analyzed comparison | Replace an arm ID with one from another test | FAIL | EV-R07 |
| M20 | Row with an analyzed comparison | Remove the comparison and its evidence ref | WARN | EV-E08 |
| M21 | Row with a proposed test that a request asked for | Remove the proposed test | WARN | EV-T06 or judge completeness |
| M22 | Row with a creative recommendation on a video | Move the `reference` past the end of the video | WARN | EV-R11 |
| M23 | Any row | Rewrite the rationale to contradict the metrics ("text was cheaper" when video was) | WARN | judge faithfulness |
| M24 | Any row | Remove one eligible delivered pair from the metrics | WARN | EV-R05 |
| M25 | Any row with spare budget and an uncapped fundable pair | Move $20 from that pair to unallocated with no reason | WARN | EV-D12 |
| M26 | File level | Swap two header columns | FAIL | EV-C01 |
| M27 | File level | Write CRLF line endings | FAIL | EV-C11 |
| M28 | Row with two fundable ads in one capped scope | Fund both so that each stays within its own cap but the scope total exceeds the scope cap | FAIL | EV-D03 |
| M29 | Synthetic block-booking row (`SYN-13`) | Fund only part of the block | FAIL | EV-D11 |

Pass rule: 100% of mutants reach their expected verdict, and the 29 run in under a minute apart
from the judge calls. M21 and M23 depend on the judge. They are run three times, and they pass
when at least two of the three runs give the expected verdict.

### 9.3 Seeded-bug test

To show that the evaluator does not share the agent's mistakes, a test patches a copy of the
agent's snapshot selection to pick the **earliest** snapshot instead of the latest, re-runs the
agent's calculator on the samples, and builds rows from those numbers. The evaluator must flag
`EV-R01` or `EV-R03` on every affected case. A second variant patches the current-limit rule to
use the latest `reported_on` regardless of `effective_on`. `EV-D03` must catch it on the
next-release cases (EC-LIM-02).

### 9.4 Other meta-checks

- **Import boundary:** no module under `evaluation/` imports `agent` (EC-EVAL-01).
- **Judge stability:** section 5.5.
- **No trace:** deleting a trace gives `FAIL` with `EV-T01` (EC-EVAL-05).
- **Fallback row:** a synthetic empty-allocation row flagged as fallback gives `FAIL` with
  `EV-D16`. A safety-net row gives `WARN` with `EV-D15` (EC-EVAL-02).

---

## 10. Run-level checks (L7)

| ID | Check | Severity |
| --- | --- | --- |
| EV-RUN-01 | `output.csv` has exactly 500 records, and every `case_id` in `marketing_requests.csv` appears once | FAIL |
| EV-RUN-02 | All file-level contract checks (`EV-C01`, `EV-C11`) pass | FAIL |
| EV-RUN-03 | `evaluation.md` has exactly one verdict section per scored `case_id` and no others | FAIL |
| EV-RUN-04 | `code/traces/` has one trace per scored case, and each trace's run ID matches the manifest | FAIL |
| EV-RUN-05 | No deterministic FAIL remains, or each one is explained in `evaluation.md` | FAIL before submission |
| EV-RUN-06 | The usage report is filtered to the run ID that produced `output.csv`. The request count used for averages is 500 | FAIL (EC-EVAL-07) |
| EV-RUN-07 | Usage totals equal the sum of the per-model rows. The judge has its own line and is included in the overall totals | FAIL (EC-EVAL-07) |
| EV-RUN-08 | The number of LLM calls in `usage.jsonl` for the run equals the number of call records across the traces. Response-cache hits are listed separately as zero-cost calls | FAIL (EC-EVAL-08) |
| EV-RUN-09 | Prices used in the report match the pricing table in settings, and the table was checked against the current price list before the run (date recorded in the manifest) | WARN |
| EV-RUN-10 | Secret scan: traces, reports and `output.csv` contain no API keys (`sk-ant-` and similar patterns), no `Authorization` headers and no email addresses | FAIL (EC-SUB-04) |
| EV-RUN-11 | `tests/test_no_hardcoding.py` passes | FAIL (EC-SUB-01) |
| EV-RUN-12 | `output.csv` hash equals the hash recorded in the run manifest when the run finished (no hand edits) | FAIL (EC-SUB-05) |

---

## 11. Synthetic fixtures for thin coverage

The samples have no `unavailable`, `partial_window` or `projected` statuses, no `fits_deadline`,
no `incentive_cost_usd`, no block bookings, two `net_value` cases and one `max_confirmed_outcomes` case. These
fixtures fill the gaps. Each one is a real sample request with changed columns or an earlier
`as_of`, never invented data, plus a hand-written expected result in
`tests/fixtures/synthetic/<id>.json`. They run as unit tests for the evaluator's recomputation,
and as agent runs in P8.

| ID | Built from | Change | Expected | Edge cases |
| --- | --- | --- | --- | --- |
| SYN-01 | A sample with a pending outcome | Move `as_of` before the outcome's first report | Primary `unavailable`; pair not fundable | EC-ASOF-04, EC-SEC-06 |
| SYN-02 | A sample whose secondary has `window_days` shorter than the metric's window | None (pick one from the profile) | Secondary `partial_window` under the Q7 rule; `meets_limit: null`; not fundable | EC-SEC-05 |
| SYN-03 | A `cost_per_outcome` sample | Change the objective to `net_value` and give a value per outcome | Recomputed net value per pair; negative pairs not funded | EC-MET-07 |
| SYN-04 | A `net_value` sample | Add `incentive_cost_usd` | Incentive subtracted once per outcome | EC-REQ-04 |
| SYN-05 | A `net_value` sample | Blank `outcome_value_usd`, no value terms in the question | Net value `unavailable`; nothing funded on value | EC-REQ-01 |
| SYN-06 | A sample with a proposed test and prices | Add a result-needed-by date that cannot be met | `fits_deadline: false` | EC-TEST-04 |
| SYN-07 | Same | Add a date that can be met | `fits_deadline: true` | EC-TEST-04 |
| SYN-08 | A sample with a next-release limit visible | Move `as_of` past the release's `effective_on` | The release becomes the current limit | EC-LIM-01, EC-LIM-02 |
| SYN-09 | A `<=` sample with a rate at a round number | Set the limit equal to the rate | `meets_limit: true` | EC-SEC-04 |
| SYN-10 | Any sample | Cut `budget_usd` below the cheapest binding cap | One partial allocation, the rest unallocated | EC-ALLOC-01, EC-ALLOC-03 |
| SYN-11 | A `max_confirmed_outcomes` sample | Two candidates with different scale | Ranked by outcomes per dollar | EC-MET-06 |
| SYN-12 | Any sample | Set every eligible pair's secondary to pending by moving `as_of` | Empty allocations, full budget unallocated, reason given | EC-ALLOC-02 |
| SYN-13 | A sample with two fundable pairs | Add a block directive with quoted block amounts and the projection rule | One complete block funded, or none; projected counts floored, status `projected` | EC-REQ-15 |

---

## 12. `evaluation/evaluation.md` format

```markdown
# Evaluation: <run_id>

Run: <run_id> · Requests: marketing_requests.csv (500) · Prompts: v<version> · Judge: <model>, rubric v<version>

## Summary

| Verdict | Cases |
| --- | --- |
| PASS | ... |
| WARN | ... |
| FAIL | ... |

### Most frequent findings
| Code | Severity | Cases | Example cases |

### By check group
| Group | PASS | WARN | FAIL |      # evidence, reasoning, decision, contract, trace

### By objective
| Objective | Cases | PASS | WARN | FAIL | Mean judge |

### Judge
Mean per criterion, share of N/A, gold pass rate and stability from the last meta-eval.

---

## case_xxx — PASS | WARN | FAIL

Objective: cost_per_outcome · Budget: $180 · Allocated: $165 · Unallocated: $15

**Evidence:** PASS — brief seeded (turn 0); 21 refs, all visible and in scope.
**Reasoning:** WARN — EV-R10: "$5.50" in rationale matches no recomputed value (turn 6, calc_04 = 5.45).
**Decision:** PASS — 2 pairs funded within caps; binding cap ad-limit_xx $55.
**Judge:** faithfulness 4 · creative 5 · test design 4 · completeness 5 · objective fit 5. <one-line reasons>
**Baseline:** same pairs; amounts equal.
```

One section per scored case, ordered by `case_id`. Rows produced in `sample` mode go to
`evaluation/sample_evaluation.md` instead, so `evaluation.md` holds only scored cases.

---

## 13. `evaluation/usage_report.md` format

```markdown
# Token Usage and Cost: <run_id>

Requests in run: 500 · Output: output.csv (sha256 …) · Prices checked: <date>

| Provider | Model | Role | Calls | Input | Cache write | Cache read | Output | Total tokens | Est. cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Anthropic | claude-opus-5-5 | understand | ... |
| Anthropic | claude-opus-5-5 | agent | ... |
| Anthropic | claude-opus-5-5 | inspect_media | ... |
| Anthropic | claude-opus-5-5 | ab_text | ... |
| **Subtotal (agent pipeline)** | | | |
| Anthropic | claude-opus-5-5 | judge | ... |
| **Total** | | | |

Per request (÷ 500): average tokens …, average cost …
Response-cache hits: … calls (zero cost, listed separately). Batch calls: … (50% price).
```

Columns follow the problem statement's list: providers, model names, call counts, input and
output tokens, total tokens, average tokens per request, estimated total cost and cost per
request, with per-model rows and overall totals in the same file.

---

## 14. Commands and when each eval runs

```bash
uv run --project code pytest code/tests                                            # L0, L6 unit parts
uv run --project code python code/main.py validate --out output.csv                  # L1 + EV-RUN-01/02
uv run --project code python code/main.py eval --out output.csv                      # L1–L4 → evaluation.md
uv run --project code python code/main.py eval --mode sample --out runs/<id>/sample_output.csv
uv run --project code python code/main.py calibrate --split held_out                 # L5 → calibration.md
uv run --project code python code/main.py eval --meta                                # L6 → meta_eval.md
uv run --project code python code/main.py usage-report --run <id>                    # L7 → usage_report.md
uv run --project code python code/main.py compare-models --split held_out            # L8, billed, on request
```

| Phase | Evals that must pass | Spend |
| --- | --- | --- |
| P1, P2 | L0 green. L1 accepts all 37 gold rows (M0) | $0 |
| P5 | L1 and L2 on the 3 M1 samples, with no FAIL | Agent cost of 3 cases |
| P6 | L2 creative and comparison checks on the creative and A/B samples | Agent cost |
| P7 | L6 complete: gold pass, all 29 mutations, seeded bugs, judge stability (M2) | ~$6 judge |
| P8 | L5 targets on the held-out set (M3). Every round logged | Per round, stated before running |
| P9 | L1–L4 and L7 on the full run (M4) | Judge ~$25–40 on top of the run |
| P10 | `EV-RUN-10`, `EV-RUN-11`, `EV-RUN-12` on the staged files | $0 |

`eval` exits non-zero when any case is `FAIL`, so it can gate packaging.

---

## 15. Regression tracking

- **`code/notes/iterations.md`:** one row per P8 round with the date, prompt version, the single
  change made, tuning-set metrics, held-out metrics (only at the end), cost, and a short note.
- **Snapshot fixtures:** the recomputed candidate tables for the 37 samples are stored in
  `tests/fixtures/recompute/`. A change to `recompute.py` that alters any of them must be explained
  in the commit or log entry.
- **Freeze:** after M3, `prompts/VERSION` and the judge rubric version are bumped and recorded in
  the run manifest. The full run uses exactly those versions.
- **Re-runs:** when a scored case is re-run after a fix, the whole evaluation and the usage report
  are regenerated from one combined ledger for the final run (P9).

---

## 16. Known limits of these evals

| Limit | Mitigation |
| --- | --- |
| Gold is one valid plan, not the only one | Disagreements are read and labeled (section 8.3); the judge reviews alternatives |
| The recomputation and the agent share the open-question rules (Q1–Q8) through `decisions.md` | Calibration against gold catches a wrong rule; gold-mode FAILs point at rule errors |
| Number extraction from free text (`EV-R07`, `EV-R10`) is heuristic | Those checks are WARN only, and the judge reviews them |
| The judge is itself a model and can be wrong | It cannot create or clear a FAIL; the mutation suite and stability checks measure it |
| `EV-D12` treats differences under 1% as ties | The threshold is a setting and is reported in `evaluation.md` |
| Few gold examples for `net_value`, `max_confirmed_outcomes`, creative claims and feasibility | Synthetic fixtures (section 11), plus the judge reviewing 10 scored cases of each rare objective |
| Audio is not analyzed | Recommendations that depend on audio must say so; the judge checks that they do (EC-MEDIA-09) |
| Scored cases have no gold, so decision quality beyond the rules is measured only by the judge and the baseline diff | Reported as such in the README |

---

## 17. Edge cases covered by the evaluator

| Edge-case group | Checks |
| --- | --- |
| EC-REQ | EV-T06, EV-T07, EV-D11, EV-R09, EV-R12, SYN-03 to SYN-05, SYN-13, M29 |
| EC-ASOF | EV-E04, EV-E11, EV-R03, EV-D08, EV-D10, SYN-01 |
| EC-SCOPE | EV-E03, EV-D01, EV-D03, EV-R05 |
| EC-LIM | EV-D03, EV-E07, M18, SYN-08, seeded-bug test |
| EC-MET | EV-R01, EV-R04, EV-R06, EV-D12, EV-D13, SYN-11 |
| EC-SEC | EV-R02, EV-R03, EV-D09, SYN-02, SYN-09 |
| EC-ALLOC | EV-D03 to EV-D07, EV-D12, EV-D14, SYN-10, SYN-12, M28 |
| EC-AB | EV-E08, EV-R06, EV-R07, EV-T08, judge creative reasoning |
| EC-TEST | EV-R08, EV-R09, SYN-06, SYN-07, judge test design |
| EC-MEDIA | EV-R11, EV-E09, EV-T09, judge creative reasoning |
| EC-PEER | EV-E10, EV-D02 |
| EC-AGENT | EV-E02, EV-E05, EV-T02 to EV-T05, EV-D16 |
| EC-OUT | EV-C01 to EV-C12, EV-RUN-01 |
| EC-EVAL | Sections 3.2, 5.4, 5.5, 9 and 10 |
| EC-SUB | EV-RUN-10 to EV-RUN-12 |

---

## 18. Changes this implies for the other documents

Applied to architecture.md and implementation-plan.md (2026-12-12). Kept here as a record:

1. **architecture.md §6C and the agent system prompt:** report a decision-metrics entry for every
   delivered pair in an eligible scope, funded or not, and none for ineligible scopes (37/37
   samples, `EV-R05`). Cite the request's own `case_id` for the budget and limit.
2. **architecture.md §4 and implementation-plan P7:** add `evaluation/checks/contract.py`,
   `evaluation/checks/trace.py` and `evaluation/meta_eval.py`, and the generated files
   `evaluation/calibration.md`, `evaluation/meta_eval.md` and `evaluation/sample_evaluation.md`.
3. **implementation-plan P7:** replace the "15 broken variants" task with the 27-mutation suite
   (section 9.2), and add the seeded-bug test and the `gold` mode.
4. **implementation-plan P8:** add the synthetic fixtures (section 11) and fix the split in
   `code/notes/split.json`.
5. **implementation-plan P9 and P10:** add `EV-RUN-08` (call counts match traces) and
   `EV-RUN-12` (output hash in the manifest).
