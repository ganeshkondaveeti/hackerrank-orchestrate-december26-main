# Architecture: Campaign Budget Allocation Agent

This document describes how the solution in `code/` answers the 500 scored requests in
`dataset/marketing_requests.csv`. For each request it writes one row of `output.csv` and then
evaluates its own decisions. It follows the [problem statement](../problem_statement.md), the
[JSON field guide](../dataset/output_json.md), [SUBMISSION.md](../SUBMISSION.md) and the
challenge brief. The phased build is in [implementation-plan.md](implementation-plan.md), and
the edge cases, with data counts and stable IDs (`EC-…`), are in [edge-case.md](edge-case.md). The
evaluation spec, with check IDs (`EV-…`), is in [evals.md](evals.md).

**Approach in one paragraph.** A Claude agent decides each plan. It reads the request and the
brief. It investigates performance, A/B results and creatives through tools. It looks at images
and video frames with vision. Then it proposes the allocation, the creative changes and the
tests. Deterministic Python does three supporting jobs:

1. It serves the data through tools that enforce the `as_of` cutoff.
2. It acts as a calculator for the agent, so the numbers the agent quotes are exact.
3. It checks the proposed plan for eligibility, caps, budget, the secondary limit and contract
   format, and sends violations back for the agent to fix.

The rule is that the LLM reasons and decides, and code supplies and checks the facts.

---

## 1. Challenge requirements and where each is met

| Requirement | Where it is met |
| --- | --- |
| Read the provided CSV files and local media files | `agent/data/` (CSV, SQLite, briefs) and `agent/creative/` (images, plus video frames extracted from the local `.mp4` files) |
| Produce `output.csv` with the exact schema | `agent/io/csv_writer.py` and the `validate` command (section 12) |
| Include an evaluation workflow | `code/evaluation/` (section 14): deterministic checks, an LLM judge, sample calibration, evaluator self-tests and model comparison. Full spec in [evals.md](evals.md) |
| No hardcoded test labels or file-specific answers | Section 16 policy, enforced by a test |
| Not purely deterministic or regex-based | An LLM agent with tool use, vision for creatives, and LLM structured extraction, judging and test design (section 2.2) |
| Tools to get the brief, query performance and inspect creatives | Tool catalog (section 7) |
| Use completed comparisons or propose what to test next | Comparison tools and the agent's test design (section 10) |
| Leave unsupported spend unallocated and explain what would change the plan | Agent instructions, `check_plan` guardrails and the `rationale` (sections 9 and 11) |
| Code zip of `code/` without virtual environments, `node_modules`, build artifacts or `dataset/` | Packaging (section 19) |
| Chat transcript zip containing `log.txt` and `agent-trace.zip` | AGENTS.md and SUBMISSION.md flow (section 19) |

---

## 2. Design principles

### 2.1 Principles

| Principle | What it means in the code |
| --- | --- |
| **The agent decides, code checks** | Claude chooses which ads to fund, where, and how much. It also decides which creative to keep, edit or make, which test to propose, and how to explain the plan. Code never chooses an allocation. It only accepts a plan or rejects it with reasons. |
| **Numbers come from tools** | The agent gets every rate, cost per outcome and pooled result from the `compute_metrics` and `estimate_test` tools, and cites the result ID. A reconciliation step rejects any number in the output that does not match a tool result. |
| **Cutoff is enforced in one place** | All historical data goes through `AsOfView`, which hides records reported after the cutoff and labels results that have not settled as pending. The agent cannot see data reported after `as_of`. |
| **Unsupported spend stays unallocated** | The system prompt tells the agent to fund only what confirmed evidence supports, and the guardrails enforce it. Money with no supported destination is left unallocated with a reason. |
| **Every claim has a source** | Every record a tool returns carries its source ID. The agent must cite IDs that a tool actually returned. Invented IDs fail validation. |
| **Behavior is general** | Prompts, tools and rules describe how to reason about any campaign. Nothing is specific to a case, campaign or file (section 16). |
| **Runs are traced and reproducible** | Every tool call and LLM call is traced, with token usage. LLM responses are cached by request hash, so a rerun of unchanged inputs costs nothing. |

### 2.2 Where AI is used

This list doubles as a talking-points summary for the AI interview.

| Capability | Model use |
| --- | --- |
| Understanding the request | Structured extraction from the free-text `question`: asks, value terms, test prices, deadlines, directives |
| Investigation | An agent loop with tool use. Claude chooses which scopes, deliveries, tests and segments to examine |
| Creative understanding | Vision on images and on video frames extracted at segment timestamps. Copy and CTA are interpreted against the placement and audience |
| Decision | Claude weighs the primary metric against the secondary limit, pending results, caps, A/B evidence and creative fit, then proposes allocations |
| Test design | Claude proposes the arms, what varies, what stays fixed, and a decision rule. A tool computes cost and timing |
| Creative briefs | Claude writes new-creative briefs: scene, copy, CTA, and the evidence behind them |
| Interpreting A/B text | Claude turns free-text `changed_element` and `held_fixed` into structured lists and checks whether the comparison isolates one element |
| Evaluation | An LLM judge scores faithfulness, the reasoning behind creative claims and test design, and whether the plan answers every ask |
| Model comparison | The evaluator can run the samples on different models or effort levels and compare quality against cost |

### 2.3 Where deterministic code is used, and why

| Component | Why it is code rather than an LLM |
| --- | --- |
| Data access and cutoff filtering | Must be exact and impossible to bypass |
| Calculator tools (metrics, test cost and timing) | LLM arithmetic is unreliable. The agent calls the calculator the way a person uses a spreadsheet |
| `check_plan` guardrails and the output contract | Hard limits (eligibility, caps, budget, schema) must never be broken |
| Evaluator's independent recomputation | An evaluator must not trust the system it is grading |

---

## 3. System overview

```text
                         dataset/ (read-only)
  marketing_requests.csv   campaign_briefs/*.md   *.sqlite   media/ (60 jpg, 28 mp4)
            │                     │                  │          │
            ▼                     ▼                  ▼          ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │ DataStore (read-only SQLite, brief parser, media loader)             │
 └──────────────────────────────┬───────────────────────────────────────┘
                                ▼
                    AsOfView(case_id, as_of)   ← the only path to historical data
                                │
 ┌──────────────────────────────┼───────────────────────────────────────┐
 │ Per-case orchestration                                               │
 │                                                                      │
 │ A. Understand the request   (LLM, structured output → RequestFacts)  │
 │ B. Seed the evidence        (tools → compact evidence overview)      │
 │ C. Agent loop               (Claude + tools, bounded turns)          │
 │      ├─ data tools: scopes, deliveries, outcomes, secondary, limits  │
 │      ├─ calculator tools: compute_metrics, estimate_test             │
 │      ├─ comparison tools: get_ab_test, analyze_ab_test               │
 │      ├─ creative tools: get_creative, inspect_media (vision sub-call)│
 │      ├─ check_plan(plan)  → guardrail violations, revise and retry   │
 │      └─ submit_plan(plan) → ends the loop                            │
 │ D. Reconcile and validate   (numbers match tool results, contract,   │
 │                              business rules; on failure → back to C) │
 │ E. Write the row, the trace and the usage ledger                     │
 └──────────────────────────────┬───────────────────────────────────────┘
                                ▼
           output.csv (repo root) · code/traces/<case_id>.json
                                ▼
 ┌──────────────────────────────────────────────────────────────────────┐
 │ Evaluator (code/evaluation/)                                         │
 │ deterministic checks · LLM judge · baseline planner · calibration    │
 │ on samples · model comparison                                        │
 │   → evaluation/evaluation.md · evaluation/usage_report.md            │
 └──────────────────────────────────────────────────────────────────────┘
```

---

## 4. Repository layout

```text
code/
├── README.md                    # setup, one reproduce command, approach summary (required)
├── architecture.md              # this document
├── implementation-plan.md       # phased build plan (P0–P10)
├── edge-case.md                 # edge-case catalog with data counts and EC- IDs
├── evals.md                     # evaluation spec: layers, EV- check catalog, judge, mutations
├── pyproject.toml / uv.lock     # dependencies (anthropic, pydantic, imageio-ffmpeg, pillow)
├── settings.example.toml        # model per role, effort, turn limits, pricing; no secrets
├── main.py                      # CLI: run | run-one | validate | eval | calibrate | compare-models | usage-report
├── agent/
│   ├── config.py
│   ├── models.py                # Pydantic: Request, RequestFacts, Plan, output contract objects
│   ├── data/
│   │   ├── store.py             # read-only sqlite (mode=ro), media paths
│   │   ├── asof.py              # AsOfView: cutoff filter, snapshot choice, status labels
│   │   └── briefs.py            # parses campaign_briefs/*.md (by the "Campaign ID" line)
│   ├── tools/                   # tool functions + JSON schemas (strict) exposed to Claude
│   │   ├── registry.py
│   │   ├── data_tools.py        # scopes, deliveries, outcomes, secondary, limits, peers
│   │   ├── calc_tools.py        # compute_metrics, estimate_test
│   │   ├── ab_tools.py          # get_ab_test, analyze_ab_test
│   │   ├── creative_tools.py    # get_creative, inspect_media, get_video_segments
│   │   └── plan_tools.py        # check_plan, submit_plan
│   ├── creative/
│   │   ├── inspector.py         # vision sub-calls, cached per (media, focus, frames)
│   │   └── frames.py            # imageio-ffmpeg frame extraction (no system ffmpeg needed)
│   ├── guardrails.py            # check_plan rules (section 9)
│   ├── reconcile.py             # every output number must match a tool result
│   ├── understand.py            # stage A: RequestFacts extraction
│   ├── agent_loop.py            # stage C: Messages API tool loop
│   ├── orchestrator.py          # per-case flow, concurrency, grouping by campaign
│   ├── llm/
│   │   ├── client.py            # SDK wrapper: caching, fallbacks, usage capture
│   │   ├── cache.py             # on-disk response cache
│   │   └── prompts/             # versioned system prompts and rubrics (general, no case data)
│   └── io/
│       ├── csv_writer.py        # exact header, UTF-8, LF, compact JSON
│       └── trace.py             # per-case trace + usage ledger (JSONL)
├── evaluation/
│   ├── main.py                  # evaluator entry point (modes: scored | sample | gold)
│   ├── checks/                  # independent deterministic checks (no imports from agent/)
│   │   ├── contract.py          # EV-C: output format, re-implemented independently
│   │   ├── recompute.py         # candidate table from plain SQL
│   │   ├── evidence.py          # EV-E
│   │   ├── reasoning.py         # EV-R
│   │   ├── decision.py          # EV-D
│   │   └── trace.py             # EV-T: check_plan, reconciliation, asks, tool use
│   ├── baseline.py              # rule-based reference planner (a signal for the evaluator only)
│   ├── judge.py                 # LLM judge
│   ├── calibrate.py             # agent on the 37 samples vs sample_output.csv
│   ├── meta_eval.py             # evaluates the evaluator: gold pass, mutations, seeded bugs
│   ├── compare_models.py        # model / effort / prompt comparison on the samples
│   ├── evaluation.md            # generated: one verdict per scored case_id
│   ├── sample_evaluation.md     # generated: verdicts for the agent's sample rows
│   ├── calibration.md           # generated: agent vs gold on the samples
│   ├── meta_eval.md             # generated: evaluator self-test results
│   └── usage_report.md          # generated: tokens and cost of the submitted run
├── traces/                      # generated scored agent traces (shipped in code.zip)
└── tests/
```

---

## 5. Data layer

### 5.1 Sources and join keys

```text
marketing_requests.csv ──case_id──► case_scopes (client scopes: eligible, max_spend_usd)
        │                                  │ scope_id
        │ campaign_id                      ▼
        ▼                          delivery_report ──ad_id──► ads (ad_source: campaign | peer)
 campaign_briefs/<brand>.md                │ delivery_id              │ media_path
                                           ├──► outcome_reports       ▼
                                           ├──► secondary_reports   media/<brand>/*.jpg|mp4
                                           ├──► video_segment_metrics
                                           └──► ab_tests (comparison_id, arm_id)
 ad_limits (scope_id, ad_id) ── per-ad caps: max_spend_usd and/or remaining_capacity
```

| Table | Rows | Role |
| --- | --- | --- |
| `case_scopes` | 1,239 | Client scopes have a `case_id`, `eligible` and an optional `max_spend_usd`, which caps the **total** allocated to the scope across all ads (Q8). Peer scopes have all three NULL (45 rows). |
| `ads` | 221 | 207 campaign ads and 14 peer ads. Holds copy, CTA, `media_path` and the related client `campaign_id`. `media_path` is empty for 8 text-only ads and lists several images, one per line, for 6 carousel ads. 3 ads have no copy and 18 have no CTA. |
| `delivery_report` | 2,155 | Impressions, clicks, interactions, video starts and spend for each delivery. |
| `outcome_reports` | 4,571 | Funnel and outcome counts, with several snapshots per `(delivery_id, event)`. A row with `settles_on` set means pending. |
| `secondary_reports` | 2,193 | Numerator, denominator and window for the secondary metric. A row with `settles_on` set means pending. |
| `ab_tests` | 210 | Arm assignments, plus free-text `changed_element` and `held_fixed`. |
| `video_segment_metrics` | 594 | Retention and CTA clicks for each timestamp range. |
| `ad_limits` | 792 | Caps for a specific ad in a specific scope, with `effective_on` and a reason. A cap of `0.0` is a hard stop. 194 scope and ad pairs have more than one limit, usually in the order provisional, updated approval, next release (see rule 4 below). |

### 5.2 Cutoff rules (`AsOfView`)

1. **Visibility.** A record is visible only when its date is on or before `as_of`. The date is
   `reported_on` for reports, A/B rows, segments and limits, and `delivery_date` for deliveries.
2. **Snapshot selection.** For each `(delivery, event)` or `(delivery, metric)`, use the latest
   visible snapshot. 167 outcome pairs have more than one.
3. **Status labels:**
   - `confirmed`: the count is present. A measured zero stays `confirmed`. For a pair's
     secondary metric, every delivery's latest snapshot must be settled.
   - `pending`: the latest visible snapshot has `settles_on` set. For a pair, the primary is
     `pending` when no delivery is settled, and the secondary when any delivery is unsettled.
   - `unavailable`: no visible record, or a pooled denominator of zero.
   - `partial_window` (Q7, settled): only when a numeric window is stated for the metric (a day
     count in its name, or an explicit number of days in the request or brief) and
     `window_days` is shorter. Otherwise a settled snapshot is `confirmed` whatever its
     `window_days`: gold confirms windows of 3, 4, 6 and 7 days, including two different windows
     for one metric. Deliveries with different windows are not pooled (EC-SEC-05).
   - `projected`: a forecast the request asks for, such as the block-booking projection in §8.
4. **Limits (Q2, settled).** For each `(scope, ad)` pair, consider the limits with
   `reported_on <= as_of`. The **current** limit is the one with the latest `effective_on` that
   is on or before `as_of`, and a tie goes to the later `reported_on`. Earlier limits are
   superseded, even when the current one is lower (EC-LIM-01, EC-LIM-04). A limit that is
   reported in time but takes effect after `as_of` (a "next release") does not apply today. It
   is reported as "what would change the plan", together with its effective date (EC-LIM-02).

   Example from the data:

   | Limit | Cap | Effective | Reported |
   | --- | --- | --- | --- |
   | Provisional | $125 | 12-11 | |
   | Updated approval | $0 | 12-16 | |
   | Next release | $125 | 12-21 | 12-17 |

   With `as_of` = 12-17, the current limit is the $0 hard stop.
5. **Facts in the question.** Terms with a "published" or "effective" date go through the same
   visibility check.
6. **Peers.** Peer data is found through peer ads that carry the client's `campaign_id`. It is a
   benchmark only when the goal, audience and window are comparable, and it is never funded.

---

## 6. Per-case flow

### A. Understand the request (LLM, structured output)

`client.messages.parse` with a Pydantic `RequestFacts` model. It extracts:

- **asks:** the deliverables the answer must contain, such as a per-market cushion, claims per
  $100, a sensitivity rate, or a single lead product
- **value terms:** per-ad contribution, with published and effective dates
- **test pricing:** per-arm price, fees and minimum per arm
- **result-needed-by date**
- **allocation directives:** a single lead ad, a maximum number of placements, named markets,
  filling to the cap, a reserve amount, or a single complete block booked at its signed amount
  with no partial blocks (10 scored requests)
- **block quotes and projection rules:** the quoted block amount for each option, and how the
  request wants outcomes projected, for example "block budget ÷ historical spend × outcomes,
  rounded down"
- **the counting rule** for qualifying outcomes
- **named entities:** markets, ads and comparisons the question mentions

Code then checks the extraction against the data. A named scope must belong to the case, a
named ad must belong to the campaign, and every dated fact gets the visibility check. Anything
that fails is dropped and logged.

### B. Seed the evidence (deterministic, compact)

To save agent turns, the first user message already includes a compact overview:

- the brief: goal, qualifying outcome, budget, testing allowance and deadline
- the request columns and `RequestFacts`
- the client scopes, with eligibility, caps and dimensions
- one summary line per delivery: ad, scope, date, spend, the outcome status, and the source IDs
- the IDs of applicable ad limits, A/B tests touching the case, and the available video segments

Detailed records, metric calculations and creative inspection are left to the agent. It fetches
them through tools when it decides they matter. That investigation is where the reasoning
happens.

### C. Agent loop (Claude with tools)

- **Implementation:** a manual Messages API tool loop. A manual loop gives full control of
  per-turn logging, guardrail feedback and turn limits.
- **Model:** `claude-opus-5-5` with adaptive thinking and an explicit effort setting.
- **System prompt** (general, section 16). It covers:
  - the role and the objective semantics
  - report a `decision_metrics` entry for every delivered `(ad, scope)` pair in an eligible
    scope, funded or not, and none for ineligible scopes (the pattern in 37 of 37 samples,
    checked by evals.md `EV-R05`)
  - cite the request's own `case_id` as the source for the budget and the secondary limit (every
    sample does)
  - how to treat pending and partial results
  - "fund only what confirmed evidence supports; leave the rest unallocated with a reason"
  - credit a specific creative element only when a comparison isolates it
  - check the copy language against the audience language
  - peer benchmarks require a comparable goal, audience and window
  - cite exact timestamps, image details or lines of copy
  - quote numbers only from calculator results
  - finish by calling `check_plan`, then `submit_plan`
- **Typical sequence:**
  1. Review the overview.
  2. Call `compute_metrics` for the candidate (ad, scope) pairs.
  3. Call `get_ab_test` and `analyze_ab_test` where a test exists.
  4. Call `inspect_media` when a creative detail could change the decision.
  5. Draft a plan.
  6. Call `check_plan`. If there are violations, revise and call it again.
  7. Call `submit_plan`.
- **Limits:** 12 turns at most. Parallel tool calls are allowed, and all results come back in a
  single user message. If the limit is reached without a submitted plan, the loop sends one
  final message asking the agent to submit its best plan that passes the guardrails.

### D. Reconcile and validate (deterministic)

1. **Numbers.** Every metric value, cost, rate and feasibility figure in the submitted plan must
   equal a value returned by a calculator call in this case's trace, matched by result ID. A
   mismatch goes back to the agent as a correction message.
2. **Contract and business rules** (section 12). A failure goes back to the agent.
3. **Last resort.** After two correction rounds, any allocation that still breaks a hard limit
   is cut down to the binding cap, or to zero. The cut is recorded in the trace and the row is
   flagged for the evaluator. This is a safety net. It never chooses ads.

### E. Write

The row goes to `output.csv` with compact JSON, UTF-8 encoding and LF line endings. The trace and
usage entries are flushed at the same time.

---

## 7. Tool catalog

Every tool runs over `AsOfView`, has a strict JSON schema (`strict: true`,
`additionalProperties: false`), and returns typed records with source IDs.

| Tool | Kind | Arguments | Returns |
| --- | --- | --- | --- |
| `get_brief` | data | `campaign_id` | Goal, audience, qualifying outcome, budget, testing allowance, deadline |
| `list_case_scopes` | data | `case_id` | Client scopes with eligibility, caps and dimensions |
| `get_ad_limits` | data | `scope_id?`, `ad_id?` | Visible limits with `max_spend_usd`, `remaining_capacity` and reason |
| `list_deliveries` | data | `scope_id?`, `ad_id?` | Visible delivery rows |
| `get_outcomes` | data | `delivery_id`, `event?` | Latest visible funnel and outcome snapshot, with status and definition |
| `get_secondary` | data | `delivery_id`, `metric` | Latest visible numerator, denominator, window and status |
| `list_peer_ads` | data | `campaign_id` | Peer ads, their deliveries and comparability fields |
| `compute_metrics` | calculator | `ad_id`, `scope_id`, or `delivery_ids[]`; `metrics[]` | Exact metric values with status, a `result_id` and source IDs (section 8) |
| `estimate_test` | calculator | `per_arm_usd`, `fees_usd`, `arms`, `rollout_total`, `delivery_days`, `settle_days`, `needed_by?` | `estimated_cost_usd`, `available_for_test_usd`, `fits_budget`, `fits_deadline` |
| `get_ab_test` | comparison | `comparison_id` or `delivery_id` | Arms, deliveries, assignment method, raw `changed_element` / `held_fixed` |
| `analyze_ab_test` | comparison | `comparison_id` | Per-arm pooled metrics (calculator), and the structured varied and held-fixed lists (LLM, cached) |
| `get_creative` | creative | `ad_id` | Copy, CTA, media type and path, brand, source |
| `get_video_segments` | creative | `delivery_id` | Segment ranges, retention and CTA clicks |
| `inspect_media` | creative (VLM) | `ad_id`, `focus`, `window_ms?` | Vision reading of an image or of frames in a window (section 13) |
| `check_plan` | guardrail | `plan` | List of violations; empty means the plan passes |
| `submit_plan` | terminal | `plan` | Ends the loop |

---

## 8. Calculator: `compute_metrics`

| Metric | Formula | Notes |
| --- | --- | --- |
| CTR | `clicks / impressions` | Diagnostic only |
| Funnel step rate | `count(step_n) / count(step_n-1)` | Shows where a creative loses people |
| `cost_per_outcome` | `Σ settled spend / Σ confirmed outcomes` | Q1: spend and outcomes come from deliveries whose latest snapshot is settled. `pending` when no delivery is settled; `unavailable` with no visible record or 0 outcomes |
| `outcomes_per_dollar` | `Σ confirmed outcomes / Σ spend` | For `max_confirmed_outcomes` |
| `net_value` | `outcomes × value − spend − outcomes × incentive` | Q4, settled (16 of 16 gold entries match). `value` comes from `outcome_value_usd`, else the question's per-ad terms visible by `as_of`, else `unavailable`. Pairs rank by net value per dollar of spend |
| Secondary rate | `numerator / denominator × 100` | `unavailable` when the denominator is 0 |
| `meets_limit` | Compared with the request's operator (`<=` or `>=`) | `null` when the rate is not confirmed. A value exactly at the limit passes |
| Cushion (pp) | `limit − rate` for `<=`, `rate − limit` for `>=` | |
| Per-$100 | `outcomes / spend × 100` | |
| Sensitivity | Recompute with an adjusted numerator and a fixed denominator | |
| Pooled | Σ numerators / Σ denominators | Only when the deliveries share the event definition and window |
| Capacity cap | `remaining_capacity × settled spend ÷ settled outcomes`, rounded down | Q3. A capacity of 0 is a hard stop |
| Block projection | `floor(block_usd ÷ historical spend × historical outcomes)` | Status `projected`. Used when the request defines this projection for block bookings; the historical figures come from the same ad's deliveries |

Every result gets a `result_id`, for example `calc_07`. The agent cites it, and reconciliation
in step D checks it.

Values are kept at full precision and rounded to two decimals only for output. The sample
`case_01` makes a good unit test: $72 for 12 orders is $6.00 per order, and 3 uninstalls out of
25 is 12%, which fails a 10% limit.

---

## 9. Allocation decisions and the `check_plan` guardrails

**The agent decides.** The prompt asks it to rank eligible candidates by the client's objective:

- `cost_per_outcome`: lowest cost per outcome first
- `max_confirmed_outcomes`: most outcomes per dollar first
- `net_value`: highest positive net value per dollar first

A candidate is fundable only when its secondary metric is confirmed and meets the limit. The
agent fills each candidate up to its binding cap, follows the request's directives, and leaves
the rest unallocated. It also weighs things a fixed rule handles badly:

- a creative that suits one placement but not another
- a cap that is about to change
- a pending result that will arrive after the decision deadline
- a completed test that reverses the ranking based on clicks
- small sample sizes

**`check_plan` enforces the hard limits** and returns violations with the binding numbers:

- The scope belongs to the case and has `eligible = 1`. The ad is a campaign ad in this campaign.
- The scope's `max_spend_usd` caps the **total** allocated to that scope across all ads (Q8).
  Each pair also stays within its **current** ad-limit `max_spend_usd` (§5.2 rule 4) and its
  capacity-implied cap (Q3). An ad limit, a remaining capacity or a scope cap of `0` is a hard
  stop. Amounts are rounded down to whole dollars.
- Each `(ad, scope)` pair appears once (`DUPLICATE_PAIR`), and amounts are whole dollars.
- Structured directives are followed (`DIRECTIVE_BREACH`), for example a single lead ad, a
  maximum number of placements, filling to the cap, a reserve, or one complete block at its
  signed amount with no partial blocks.
- Σ allocations ≤ `budget_usd`, and `unallocated_budget_usd = budget − Σ allocations`. Test
  costs are not subtracted. A budget of 0 is valid: the plan has no allocations and 0
  unallocated (one sample has this).
- Every funded pair has a confirmed primary metric and `meets_limit = true`, both backed by a
  calculator result.
- No funded pair relies on data reported after the cutoff.
- The plan includes the `RequestFacts.asks` items that have structured slots. Test feasibility
  fields appear when prices were given, and are left out when they were not
  (`UNEXPECTED_FEASIBILITY`). `fits_deadline` appears only when a result-needed-by date exists.
- **A warning, not a rejection:** funding a pair whose `net_value` is not positive gives
  `NEGATIVE_NET_VALUE`. The agent must either drop the pair or justify it.

The full list of violation codes is in implementation-plan P2. The guardrails never suggest
which ad to fund. They only say what is wrong.

---

## 10. Comparisons

### 10.1 Completed tests (`status: "analyzed"`)

`analyze_ab_test` returns pooled metrics for each arm, computed by the calculator, along with
the varied and held-fixed lists extracted by Claude.

The agent then decides:
- what the test supports
- whether it isolates one element: audience, placement and offer must be held fixed, and one
  element must change
- whether it changes the plan

The `finding` reports both metrics for each arm, which arms meet the limit, and which results
are pending. For a language comparison, the agent checks both the copy language and the
audience's language setting.

### 10.2 Proposed tests (`status: "proposed"`)

The agent proposes a test when more evidence would change the decision. It designs the arms,
`varied`, `held_fixed` and `decision_rule` (both metrics). When the request gives prices or a
result-needed-by date, it calls `estimate_test`:

```text
estimated_cost_usd     = arms × per_arm_price + one_time_fees
available_for_test_usd = budget_usd − Σ rollout allocations
fits_budget            = estimated_cost_usd ≤ available_for_test_usd   (also checks per-arm minimum, testing allowance)
fits_deadline          = start + delivery_days + settle/report days ≤ result_needed_by   (only if a date was given)
```

---

## 11. LLM layer

### 11.1 Provider, SDK and models

- **SDK:** the official `anthropic` Python SDK, Messages API.
- **Default model:** `claude-opus-5-5` for every role, with adaptive thinking. Effort is set
  explicitly per role, because Opus 5.5 defaults to `medium`. Thinking cannot be turned off.
  Sampling parameters (`temperature`, `top_p`, `top_k`) are not sent.
- **Model per role** is configurable in `settings.toml`. `compare-models` (section 14.4) measures
  other models or effort levels on the samples. Whether to switch any role is left to the project
  owner, based on the measured quality and cost.
- **Tool choice:** `tool_choice: auto`, because forced tool choice is rejected on Opus 5.5. The
  prompt names the tool to call, and strict schemas keep the inputs valid.
- **Refusal fallback:** server-side `fallbacks: "default"` (beta
  `server-side-fallback-2026-07-01`). Code checks `stop_reason` before reading content.
- **Authentication:** `ant auth login` or `ANTHROPIC_API_KEY`. Keys are never written to files,
  traces or reports.

| Role | Stage | Output | Effort | Reuse |
| --- | --- | --- | --- | --- |
| `understand` | A | `RequestFacts` (structured) | low | Once per case |
| `agent` | C | Tool calls, then the plan via `submit_plan` | high | One loop per case |
| `inspect_media` | C (sub-call) | `CreativeReading` (structured) | medium | Cached per media file, focus and frames |
| `ab_text` | C (sub-call) | Varied and held-fixed lists | low | Cached per comparison |
| `judge` | Evaluator | `Verdict` (structured) | medium | Once per case |

### 11.2 Prompt caching

The request prefix is ordered from most stable to least stable:

```text
[tools, fixed order] → [system prompt] ◄ breakpoint 1
→ [campaign block: brief, campaign creatives, peer ads] ◄ breakpoint 2
→ [case overview + RequestFacts] → [growing tool-loop history] ◄ automatic caching
```

- Each campaign block is shared by about 17 cases on average. Cases run grouped by campaign so
  the cache stays warm.
- In the tool loop, each turn reuses the previous turn's prefix.
- No timestamps and no unsorted JSON go into the prefix. The hit rate is reported from
  `usage.cache_read_input_tokens`.

### 11.3 Run modes

- **Main run:** concurrent agent loops with an asyncio semaphore, grouped by campaign.
- **Batch:** stage A, the deduplicated media inspections and the judge calls are single-shot, so
  they can go through the Message Batches API at 50% of standard price, keyed by `custom_id`.
- **Response cache:** an on-disk cache keyed by request hash is shared by every mode, so a rerun
  after a fix pays only for calls whose inputs changed.

### 11.4 Usage accounting

Every response's `usage` is written to `traces/usage.jsonl`. Each entry holds:

- the role, model and `case_id`
- input and output tokens (thinking included in output)
- cache-write and cache-read tokens
- flags for batch calls and response-cache hits

The cost comes from a pricing table in `settings.toml`. For Opus 5.5 that is $4 per million
input tokens, $20 per million output tokens and $0.20 per million cache-read tokens, plus a
cache-write multiplier and the batch discount. All rates get verified against the current price
list before the final run.

---

## 12. Output contract and validation

`agent/models.py` mirrors `output_json.md`.

**Contract checks**

- The header matches exactly:
  `case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale`
- Each `_json` cell is a compact array of objects, with `[]` when empty, `null` for values that
  cannot be reported, and `0` for a measured zero.
- Field shapes follow the guide: allocations, decision metrics with `primary` and `secondary`,
  creative recommendations, comparisons, evidence references.
- Known extra fields are allowed: `spend_usd` and `qualifying_outcomes` on decision-metric
  entries (266 of 270 gold entries carry them), `numerator` and `denominator` on metrics,
  `reference`, `reason` and `source_id` on creative recommendations, and the feasibility,
  sample-size and timing fields on proposed tests.
- Status values come from the allowed set.

**Business rules**

- All `check_plan` rules (section 9).
- Every `evidence_refs` `source_id` was returned by a tool in this case's trace and was visible
  at `as_of`.
- An analyzed comparison uses real `comparison_id` and `arm_id` values. A proposed test has a
  `null` comparison ID and a `decision_rule`.
- `decision_metrics` covers every delivered pair in an eligible scope and no pair in an
  ineligible scope. A gap is a warning, not a rejection, because it is a convention from the
  samples rather than a contract rule.

**Run-level checks** (`main.py validate`)

- Exactly 500 records, and every `case_id` from `marketing_requests.csv` appears once.
- UTF-8, LF line endings, and the file parses with Python's `csv` module.

---

## 13. Creative inspection (vision)

- **Copy and CTA.** Read from `ads`. Exact lines are quoted from the data, never paraphrased. The
  agent judges tone, offer, language and how well the copy fits the placement.
- **Media types.** `get_creative` resolves `media_path` into one of four types:
  - `text`: the path is empty (8 ads). Inspection uses only the copy and CTA, with no vision
    call (EC-MEDIA-01).
  - `image`: a single `.jpg`.
  - `carousel`: the path holds several images, one per line (6 ads). It is split into an ordered
    list of cards (EC-MEDIA-02).
  - `video`: a single `.mp4`.

  A file that cannot be found on disk is reported as `missing`, and the agent then cannot claim
  any visual details (EC-MEDIA-03).
- **Images and carousels.** Sent as base64 image blocks with the agent's focus question, for
  example "Does the image name a specific store or market?" or "Is the product visible?". Every
  card of a carousel goes into a single call, labeled `card 1..n`, and references cite the card
  number. The reply is a structured `CreativeReading` with elements, on-image text and notable
  details.
- **Videos (28).** Claude does not take video input directly, so frames are extracted locally
  with `imageio-ffmpeg`. That package bundles its own ffmpeg binary, which matters because ffmpeg
  is not installed on this machine. Frames are taken at:
  - segment boundaries and midpoints from `video_segment_metrics`, measured from the start of the
    original video
  - the opening (0 to 3 s) and the end card
  - any window the agent requests
  Each frame goes to Claude labeled with its timestamp. The reply maps scenes to ranges, for
  example "00:03–00:04: phone shot, on-screen text 'Order ahead in the app'".
- **Segment engagement.** Retention (`playbacks_at_end / playbacks_at_start`) and CTA clicks per
  segment help the agent choose what to test. Whether to fund a change is decided from qualifying
  outcomes only.
- **Caching.** Readings are cached per `(media_path, focus, frames)`. There are 88 unique files
  on disk (60 images, carousel cards included, and 28 videos). They are shared across ads and
  across the 500 cases, so most inspections are cache hits (EC-MEDIA-10).
- **Audio** is not analyzed. Recommendations that depend on audio say so.

---

## 14. Evaluator (`code/evaluation/`)

The evaluator gives one verdict per scored `case_id` across the three dimensions the problem
statement requires: evidence, reasoning and decision. This section is the summary. The full
specification, with every check ID, severity, the judge rubric, calibration metrics and the
evaluator's own tests, is in [evals.md](evals.md).

It runs in three modes: `scored` (the 500 scored rows, all checks), `sample` (the agent's rows
for the samples, plus calibration) and `gold` (the rows of `sample_output.csv`, which have no
traces, so the trace checks are skipped).

### 14.1 Deterministic checks (independent of the agent's code)

The evaluator recomputes everything from the raw tables with its own implementation, so it does
not trust the agent's calculator.

- **Evidence:** the brief was retrieved; every cited ID belongs to this case's scopes or campaign
  and was visible at `as_of`; the relevant sources were consulted (for example, a completed A/B
  test on a funded scope was referenced).
- **Reasoning:** reported metrics match the recomputation; pooled arms are compatible; the test
  cost and timing arithmetic is correct.
- **Decision:** eligibility, caps, budget and the secondary limit hold; no pending result is
  funded; directives were followed; the safety net did not have to step in.

### 14.2 LLM judge

The judge receives the trace, the evidence it cites, the output row and a rubric. It scores:

- **faithfulness:** the rationale matches the numbers
- **creative reasoning:** claims follow from the quoted copy, image or frame
- **test design:** answers the client's question, holds the right things fixed, and has a
  decision rule covering both metrics
- **completeness:** every ask in the request is answered
- **objective fit**

It returns structured scores with reasons. It never sees a gold answer for scored cases.

### 14.3 Baseline planner (a signal only)

`baseline.py` is a simple rule-based planner: rank by objective, filter by the limit, fill to the
caps. The evaluator compares the agent's allocation with it. Where they differ, the judge checks
that the agent's rationale explains why, for example a creative mismatch or an A/B reversal. The
baseline is never used to produce output.

### 14.4 Calibration and model comparison on the samples

- **`calibrate.py`** runs the agent on the 37 sample requests and compares the result with
  `sample_output.csv`. It measures allocation overlap, the amount difference, the unallocated
  difference, metric and status agreement, evidence ID recall, and comparison status and IDs. It
  is used to tune prompts and judge thresholds.
- **`meta_eval.py`** tests the evaluator itself (evals.md section 9):
  - the 37 gold rows, run in `gold` mode, get no deterministic FAIL
  - a suite of 29 mutations of gold rows (cap breach, shared scope cap, ID from after the cutoff, reversed
    operator, superseded limit, wrong test cost and others) each get their expected verdict
  - a seeded-bug test patches a copy of the agent's snapshot choice and current-limit rule, and
    the evaluator must flag every affected case
  - judge stability: 20 cases judged twice agree within 1 point in at least 90% of scores
- **Synthetic fixtures** (evals.md section 11) cover what the samples lack: the `unavailable`,
  `partial_window` and `projected` statuses, `fits_deadline`, incentive costs and the rare
  objectives.
- **`compare_models.py`** runs the same samples with different model, effort or prompt settings.
  It reports quality (calibration and judge scores) against tokens and cost, and the results go
  into the README. It spends money, so it only runs on request.

### 14.5 Outputs

- **`evaluation/evaluation.md`:** a summary of verdict counts (`PASS`, `WARN`, `FAIL`) and the
  most common failure types, then one section per `case_id` with the verdict, the reason and the
  relevant trace steps.
- **`evaluation/usage_report.md`:** generated from `usage.jsonl` for the run that produced the
  submitted `output.csv`. It lists the providers and models, the number of calls, input and
  output tokens (cache reads and writes shown separately), total tokens, average tokens per
  request, and estimated total cost and cost per request, divided by 500. It has a breakdown per
  model and overall totals, and the judge is shown on its own line.

---

## 15. Traces

`code/traces/<case_id>.json` holds:

- the request and `RequestFacts`
- the seeded overview
- every agent turn: tool calls with arguments, results and returned IDs
- every LLM call: role, model, prompt hash, usage, latency, `stop_reason`, cache hit
- each `check_plan` round with its violations
- reconciliation results and any safety-net cut
- the final row

A run manifest records the code hash, prompt versions, model IDs, settings (without secrets), the
date the price table was checked, and the SHA-256 of `output.csv` when the run finished. The
evaluator compares that hash with the file being submitted, so a hand edit is caught
(evals.md `EV-RUN-12`).
These traces are the scored agent traces that go into `code.zip`.

---

## 16. No hardcoding policy

- **No case, campaign, brand or file logic.** No `if case_id == ...`, no per-brand rules, no
  lookup tables of answers, and no IDs from the dataset in prompts or code.
- **The 37 worked samples** are used only for:
  - calibration and evaluator tuning
  - format examples in the prompt: at most one or two worked plans with their IDs stripped,
    which are then excluded from calibration scores
  The agent never looks up sample answers by ID.
- **General extraction.** Question parsing is a general LLM extraction schema, not regular
  expressions written for particular phrasings.
- **A test enforces it.** `tests/test_no_hardcoding.py` searches `agent/` and the prompts for
  dataset IDs (`case_`, `campaign_`, `ad_`, `scope_`, `delivery_` followed by digits) and for
  brand names, and fails if it finds any.
- **Mixed request IDs.** The pipeline handles the scored and sample request files the same way.

---

## 17. Reproducibility

```bash
uv sync --project code
ant auth login            # or export ANTHROPIC_API_KEY
uv run --project code python code/main.py run --requests dataset/marketing_requests.csv --out output.csv
uv run --project code python code/main.py validate --out output.csv
uv run --project code python code/main.py eval --out output.csv
uv run --project code python code/main.py usage-report
```

The project (`pyproject.toml`, `uv.lock`) lives in `code/` so that it ships in `code.zip`, and
commands run from the repository root, so they pass `--project code`.

- **Nondeterminism:** LLM decisions and text can vary between runs. The calculator, cutoff
  filtering and guardrails are deterministic, and reusing the response cache reproduces a run
  exactly. The README states this.
- **Read-only dataset:** opened with `mode=ro`, and nothing under `dataset/` is written.
- **No hand edits:** `output.csv` is produced only by `main.py run`.

---

## 18. Cost estimate (planning figures, to be replaced by measured numbers)

Assumptions: Opus 5.5, about 6 to 8 agent turns per case, good cache reuse inside the loop and
across each campaign, and deduplicated media inspection.

| Role | Input per case | Of which cache reads | Output per case (incl. thinking) |
| --- | --- | --- | --- |
| `understand` | ~3k | low | ~0.6k |
| `agent` loop | ~100k total over all turns | ~75% | ~6k |
| `inspect_media` (amortized) | ~1k | — | ~0.2k |
| `judge` | ~10k | ~30% | ~1k |

That works out to roughly $0.30 to $0.40 per case, or about $150 to $200 for 500 cases at
standard rates. Batch pricing for the single-shot roles and higher cache hit rates lower it. The
real figures come from the usage ledger.

---

## 19. Submission packaging

| Upload | Contents |
| --- | --- |
| Code zip | Contents of `code/`: README, `architecture.md`, source, prompts, `pyproject.toml` / `uv.lock`, `settings.example.toml`, `evaluation/evaluation.md`, `evaluation/usage_report.md`, `traces/`. **Excluded:** `.venv/`, `node_modules/`, caches, build artifacts, `dataset/`, the data corpus, `.env` files and keys. Built fresh from a clean `submission-stage/` directory, with no nested archive |
| Predictions CSV | `output.csv` from `main.py run` over `dataset/marketing_requests.csv`, not edited by hand |
| Chat transcript zip | `log.txt` and `agent-trace.zip` at the root of the archive (see `agent_trace_instructions.md`) |

---

## 20. Testing

| Level | What it covers |
| --- | --- |
| Unit | `AsOfView` snapshots and status labels; calculator formulas, zero denominators, both operators; `estimate_test`; `check_plan` rules; CSV writer |
| Guardrails | Deliberately broken plans (cap breach, ineligible scope, pending result funded, invented ID) are all rejected |
| Contract | The validator accepts every `sample_output.csv` row |
| Calibration | `calibrate.py` on the samples, tracked across prompt and model versions |
| Meta-eval | `meta_eval.py`: gold rows pass, 29 mutations caught, seeded bugs caught, judge stability (evals.md section 9) |
| Synthetic | 13 fixtures built from samples for statuses and objectives the samples lack (evals.md section 11) |
| Policy | `test_no_hardcoding.py` |
| Run | `validate` on the full output: 500 rows, IDs, header, encoding. Usage call counts match the traces, and the output hash matches the manifest (evals.md section 10) |

---

## 21. Open questions

| # | Question | How it gets settled |
| --- | --- | --- |
| Q1 | ~~Does an unsettled delivery's spend count toward cost?~~ **Settled:** no. Primary metrics use spend and outcomes from settled deliveries only. No pair in the data mixes settled and unsettled deliveries, so this never changes a value | `notes/decisions.md`; 244/244 gold values |
| Q2 | ~~Does an ad limit with `effective_on > as_of` apply before the decision deadline?~~ **Settled:** no. The current limit is the latest one in effect by `as_of`. Later limits are reported as "what would change the plan" | §5.2 rule 4; edge-case.md EC-LIM-01 and EC-LIM-02 |
| Q3 | ~~How should `remaining_capacity` become a spend cap?~~ **Settled:** units × the pair's settled spend per outcome, rounded down; 0 is a hard stop. One non-zero case, and it agrees; reading capacity as dollars contradicts gold | `notes/decisions.md` |
| Q4 | ~~What is the `net_value` formula?~~ **Settled:** `outcomes × value − spend − outcomes × incentive`, ranked by net value per dollar of spend | `notes/decisions.md`; 16/16 gold entries |
| Q5 | ~~Must amounts be whole dollars?~~ **Settled:** yes. All 59 sample allocations are whole dollars | implementation-plan §0 |
| Q6 | Should judge cost be included in the run totals? | Report it on its own line and include it in the overall totals |
| Q7 | ~~When is a review window `partial_window`?~~ **Settled:** only when a stated numeric window is longer than `window_days`. Otherwise a settled snapshot is `confirmed`. Never fires on this dataset | `notes/decisions.md`; 206/206 gold values (EC-SEC-05) |
| Q8 | ~~Is the scope cap per pair or per scope?~~ **Settled (found in P0):** shared. Allocations across all ads in a scope add up to at most the scope cap | `notes/decisions.md`; sample `case_16`, 57/57 funded scopes |

---

## 22. Build order

1. `DataStore`, `AsOfView`, brief parser and data tools, with cutoff unit tests.
2. Calculator tools, `check_plan`, output models, CSV writer and validator, checked against
   `sample_output.csv`.
3. LLM client: caching, fallbacks and the usage ledger. Then `understand` and the agent loop on
   a few samples.
4. Creative tools: frame extraction and vision. Then A/B tools.
5. Reconciliation and the safety net. Then calibration on all 37 samples and prompt iteration.
6. Evaluator: independent checks, judge, baseline and model comparison.
7. Full 500-case run, `validate`, `eval` and `usage-report`.
8. README, `code.zip` packaging, `log.txt` checks, and `chat_transcript.zip`.
