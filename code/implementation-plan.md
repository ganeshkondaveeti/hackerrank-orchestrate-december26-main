# Implementation Plan: Campaign Budget Allocation Agent

This plan builds what [architecture.md](architecture.md) describes so that it meets
[problem_statement.md](../problem_statement.md). It is split into phases. Each phase lists its
goal, its tasks with target files, the key interfaces, how to tell it is done, its tests, and
the model spend it needs. The phases run in order. Section 13 gives a shorter path if time runs
short.

Section numbers like "§6C" point to sections of `architecture.md`. IDs like `EC-LIM-02` point to
[edge-case.md](edge-case.md). Every edge case listed there has a test in the phase it names. IDs
like `EV-R05`, `M18` and `SYN-02` point to the checks, mutations and synthetic fixtures in
[evals.md](evals.md).

---

## 0. Facts already confirmed from the dataset

These were checked against the data before planning, so the code can rely on them.

| Fact | Consequence |
| --- | --- |
| Every `success_event` in both request files appears exactly in `outcome_reports.event`, which has 82 distinct events | Primary outcomes are looked up by exact match. No fuzzy matching |
| Every `secondary_metric` appears exactly in `secondary_reports.metric` | The secondary metric is looked up by exact match |
| All 500 scored cases have client scopes, across 30 campaigns. The 37 samples also cover all 30 campaigns | Every campaign appears in calibration |
| All 59 sample allocation amounts are whole dollars | Allocations are whole dollars (answers Q5) |
| 2 of the 37 sample rows have `allocations_json = []` | Allocating nothing is a valid outcome, and the agent must be able to choose it |
| Every ad limit cited in the samples has `effective_on = reported_on = as_of`. Across the data, 194 scope and ad pairs have several limits (provisional, updated approval, next release). For scored cases, 116 limits on case scopes are reported after `as_of`, and 68 more are reported in time but take effect after it | **Q2 settled.** The current limit is the one with the latest `effective_on <= as_of` among limits with `reported_on <= as_of`. A limit that takes effect later does not apply today (EC-LIM-01, EC-LIM-02) |
| Ad limits with `0.0` mean hard stops, for example "names the other market's parlour" or "no remaining eligible appointments" | `check_plan` treats a cap of 0 as ineligible |
| Every primary entry in the samples' `decision_metrics` has status `confirmed`. Secondary entries can be `pending` with `meets_limit: null` | Matches the rule that only confirmed pairs get funded, while unfunded pairs still get reported |
| Sample creative recommendations also carry `reason` and `source_id` beyond the guide's fields | The output model allows those optional fields |
| The objective mix in the samples is 34 `cost_per_outcome`, 2 `net_value`, 1 `max_confirmed_outcomes`. In the scored set it is 418, 52 and 30 | `net_value` and `max_confirmed_outcomes` are rare in the samples, so extra checks are needed (Phase 8) |
| ffmpeg is not installed on this machine | Use `imageio-ffmpeg`, which bundles its own binary |
| `media_path` is empty for 8 ads (text only) and lists several images, one per line, for 6 ads (carousels). 3 ads have no copy and 18 have no CTA | The media loader distinguishes `text`, `image`, `carousel`, `video` and `missing` (EC-MEDIA-01 to EC-MEDIA-04) |
| 16 of the 52 `net_value` requests have a blank `outcome_value_usd` | Value terms must come from the question. When none is found, net value is `unavailable` and the ad is not funded (EC-REQ-01) |
| In 54 scored cases, the eligible scope caps add up to less than the budget. 80 eligible scopes have no cap and 20 have a cap of 0 | Leaving money unallocated is common. A NULL cap means no scope-level cap, and a cap of 0 is a hard stop (EC-ALLOC-01, EC-SCOPE-02, EC-SCOPE-03) |
| Secondary `window_days` ranges from 2 to 8 (mostly 3 and 7). Gold confirms windows of 3, 4, 6 and 7 days, including two windows for one metric | **Q7 settled:** a settled snapshot is `confirmed` whatever its window; `partial_window` only for a stated numeric window that is longer. The rule never fires on this dataset (EC-SEC-05) |
| In 37 of 37 samples, `decision_metrics_json` lists exactly the delivered `(ad, scope)` pairs in eligible scopes, funded or not, and no pair in an ineligible scope (30 cases have such pairs). Every sample also cites its own `case_id` as a source | The agent prompt states both conventions, and the evaluator checks coverage (`EV-R05`) |
| No sample uses the `unavailable`, `partial_window` or `projected` statuses or `fits_deadline`, and no sample sets `incentive_cost_usd` (10 scored requests do) | These are covered by synthetic fixtures built from samples (evals.md section 11, P8) |
| Q1, Q3 and Q4 are settled from the samples (`notes/decisions.md`, evidence in `notes/decision_evidence.md`) | Primary metrics use settled spend and outcomes; capacity cap = units × settled spend per outcome; net value = outcomes × value − spend − outcomes × incentive, ranked per dollar of spend |
| Gold funds two ads in one scope up to exactly the scope cap and leaves money unallocated rather than exceed it (sample `case_16`). All 57 funded gold scopes are within their caps | **Q8:** the scope cap is shared across all ads in the scope. `check_plan`, the evaluator and the baseline sum allocations per scope (EC-ALLOC-10) |
| 266 of 270 gold metric entries carry `spend_usd` and `qualifying_outcomes` | The output model and `EV-C12` allow them (EC-OUT-07) |
| 10 scored requests (no sample) say "Book at most one complete block at its signed amount. No partial blocks." and define a projection: block budget ÷ historical spend × outcomes, rounded down | An all-or-nothing block directive, extracted block quotes, and a projection calculator with status `projected` (EC-REQ-15) |
| Sample `case_34` has `budget_usd = 0`, and gold returns no allocations | A $0 budget is valid input (EC-ALLOC-11) |

---

## 1. Phases at a glance

| Phase | Name | Main output | Milestone | Effort (est.) | Model spend (est.) |
| --- | --- | --- | --- | --- | --- |
| P0 | Project setup and data checks | `pyproject.toml`, settings, profiling notes, Q1–Q8 decisions | | 2–3 h | $0 |
| P1 | Data layer and cutoff | `DataStore`, `AsOfView`, brief parser, data tools | | 4–5 h | $0 |
| P2 | Calculators, guardrails, contract | `compute_metrics`, `estimate_test`, `check_plan`, output models, CSV writer, validator | **M0**: the contract validator accepts all 37 `sample_output.csv` rows | 5–6 h | $0 |
| P3 | LLM infrastructure | SDK wrapper, response cache, usage ledger, prompt files | | 3 h | < $1 |
| P4 | Request understanding | `RequestFacts` extraction and checks | | 3 h | ~$2 |
| P5 | Agent loop (minimum version) | Tool registry, system prompt, loop, reconcile, orchestrator | **M1**: valid rows written for 3 samples | 6–8 h | ~$5 |
| P6 | Creative and comparison tools | Frame extraction, vision inspector, A/B tools, `estimate_test` wiring | | 5–6 h | ~$10 |
| P7 | Evaluator | Independent checks, judge, baseline, calibration, meta-evals, reports | **M2**: `meta_eval.md` passes, and sample evaluation and calibration are generated | 7–9 h | ~$15 |
| P8 | Calibration and prompt iteration | Better prompts, measured on held-out samples. Optional model comparison | **M3**: targets in §P8 met | 4–8 h | $40–100 |
| P9 | Full scored run | `output.csv` (500 rows), `evaluation.md`, `usage_report.md` | **M4**: a submittable output | 2–3 h, mostly waiting | $150–250 |
| P10 | Packaging and submission | README, `code.zip`, traces, `chat_transcript.zip`, interview notes | **M5**: files ready to upload | 2–3 h | $0 |

The effort and spend figures are planning estimates. Spend is measured from the usage ledger
starting in P3. Before each billed run (P8 iterations, P9), the cost is stated up front and the
run waits for your approval.

---

## 2. Practices that apply to every phase

- **`log.txt`.** Append one entry per development turn, in the AGENTS.md format. After the first
  turn of each session, add a session-start entry and check that it is there.
- **No hardcoding** (§16). No dataset IDs or brand names in `agent/` or the prompts. The
  `tests/test_no_hardcoding.py` test is created in P0 and runs from then on.
- **Dataset is read-only.** SQLite is opened with `mode=ro`, and nothing is written under
  `dataset/`.
- **Secrets.** Credentials come only from `ant auth login` or `ANTHROPIC_API_KEY`.
  `settings.example.toml` holds no secrets.
- **Tests first for deterministic code.** P1 and P2 are written test-first, using the sample
  numbers as fixtures.
- **Version control.** The folder is not a git repository. If you `git init`, add a
  `.gitignore` covering `log.txt`, `output.csv`, `code.zip`, `chat_transcript.zip`,
  `agent-trace.zip`, `submission-stage/`, `.venv/`, `code/.cache/` and `code/traces/`.

---

## P0. Project setup and data checks

**Goal:** a runnable empty project and written decisions on the open questions before any
modeling code is written.

### Tasks

- [x] `code/pyproject.toml` (uv): Python 3.13. Dependencies `anthropic`, `pydantic>=2`,
      `imageio-ffmpeg`, `pillow`, `tomli-w`. Dev dependencies `pytest`, `pytest-asyncio`. Then
      `uv lock`.
- [x] `code/settings.example.toml`:
  - paths: dataset folder, output path, traces folder, cache folder
  - model and effort per role (`understand`, `agent`, `inspect_media`, `ab_text`, `judge`)
  - agent turn limit (12) and correction rounds (2)
  - concurrency (8)
  - pricing table with input, output, cache-read, cache-write multiplier and batch discount
- [x] `code/agent/config.py`: loads the settings plus environment overrides into a frozen
      dataclass.
- [x] `code/main.py`: `argparse` stub with `run`, `run-one`, `validate`, `eval`, `calibrate`,
      `compare-models` and `usage-report`.
- [x] `code/scripts/profile_data.py`: prints row counts, snapshot counts, pending counts, limit
      date patterns, and request columns that are often blank. Its output goes into
      `code/notes/data_profile.md`.
- [x] Settle Q1–Q7 from the samples. Write the decisions into `code/notes/decisions.md`:
  - **Q1** (spend for unsettled cohorts): for each sample `decision_metrics` entry, rebuild its
    `cost_per_outcome` from candidate delivery sets to see which spend the sample included.
  - **Q2:** settled (architecture §5.2 rule 4). Record the rule and the provisional / updated /
    next-release example. Confirm that every limit cited in the samples is the current limit
    under this rule.
  - **Q3** (`remaining_capacity` to spend): check `case_01`, where `ad-limit_01` has $55 and a
    capacity of 12, and other rows where capacity is set.
  - **Q4** (`net_value`): rebuild the two net-value samples.
  - **Q5:** decided, whole dollars.
  - **Q6:** report judge cost on its own line and include it in the totals.
  - **Q7** (partial review window): cross-tabulate `secondary_reports.window_days` against
    each metric name (for example `seven_day_…`) and the brief's windows. Check which windows
    the samples treat as `confirmed` and which as `partial_window`. Write down the rule
    (EC-SEC-05).
  - **Q8** (found during P0): the scope cap is shared across all ads in a scope.
- [x] `tests/test_no_hardcoding.py`.

### Done when

`uv run --project code python code/main.py --help` works from the repository root (the project lives
in `code/`). `decisions.md` has a rule for every open question,
each with the sample evidence behind it.

---

## P1. Data layer and cutoff

**Goal:** cutoff-safe access to all data through a single class.

### Tasks

- [x] `agent/data/store.py`: `DataStore` opens all 8 SQLite files read-only
      (`file:...?mode=ro`, `uri=True`), loads both request CSVs, indexes the briefs by campaign
      ID, and resolves media paths under `dataset/`. `media_path` is split on newlines into an
      ordered list. The media type comes out as `text` (empty), `image`, `carousel` (more than
      one image), `video` or `missing` (EC-MEDIA-01 to EC-MEDIA-03). Dates are parsed once, and
      a bad date raises an error (EC-ASOF-09).
- [x] `agent/data/briefs.py`: parses a brief into `Brief(campaign_id, brand, about,
      primary_metric_text, qualifying_outcome, total_budget_usd, testing_allowance_usd,
      decision_deadline_text, raw_markdown)`. The campaign ID comes from the
      `**Campaign ID** \`campaign_xx\`` line.
- [x] `agent/data/asof.py`: `AsOfView(store, request)` covering the §5.2 rules:
  - visibility filters
  - latest visible snapshot per `(delivery, event)` and per `(delivery, metric)`
  - status labels `confirmed`, `pending`, `unavailable`, `partial_window` (using the Q7 rule)
  - `current_limit(scope_id, ad_id)` returns the limit with the latest `effective_on <= as_of`
    among limits with `reported_on <= as_of`, with ties going to the later `reported_on`.
    `upcoming_limits(...)` returns limits reported in time but taking effect after `as_of`, so
    the agent can report them as "what would change the plan" (EC-LIM-01, EC-LIM-02)
  - `seen_ids`, a set of every source ID returned, used later by reconciliation and the
    evidence checks
- [x] `agent/models.py` (data part): Pydantic models `Request`, `Scope`, `Delivery`,
      `OutcomeSnapshot`, `SecondarySnapshot`, `AdLimit`, `AbArm`, `VideoSegment`, `Creative`.
      Each record carries `source_id`.
- [x] `agent/tools/data_tools.py`: `get_brief`, `list_case_scopes`, `get_ad_limits`,
      `list_deliveries`, `get_outcomes`, `get_secondary` and `list_peer_ads` (§7). Each is a pure
      function `(view, **args) -> dict`. The output is JSON-safe with sorted keys.

### Key interface

```python
class AsOfView:
    def __init__(self, store: DataStore, req: Request): ...
    def scopes(self) -> list[Scope]                            # client scopes for req.case_id
    def deliveries(self, scope_id=None, ad_id=None) -> list[Delivery]
    def outcome(self, delivery_id: str, event: str) -> OutcomeSnapshot   # latest visible, labeled
    def secondary(self, delivery_id: str, metric: str) -> SecondarySnapshot
    def ad_limits(self, scope_id=None, ad_id=None) -> list[AdLimit]  # all visible, for context
    def current_limit(self, scope_id: str, ad_id: str) -> AdLimit | None  # the one that applies today
    def upcoming_limits(self, scope_id=None, ad_id=None) -> list[AdLimit]  # effective after as_of
    def ab_arms(self, comparison_id=None, delivery_id=None) -> list[AbArm]
    def segments(self, delivery_id: str) -> list[VideoSegment]
    seen_ids: set[str]
```

### Tests (`tests/test_asof.py`, `tests/test_briefs.py`)

- Choosing the latest snapshot. Use pairs found by the profiling script.
- A record reported after `as_of` is hidden. Build this by running a sample request with an
  earlier `as_of`.
- `settles_on` set means `pending`. A zero denominator means `unavailable`.
- Limit supersession: build the provisional ($125, effective 12-11), updated ($0, 12-16) and
  next-release ($125, effective 12-21, reported 12-17) sequence. With `as_of` = 12-17, the
  current limit is $0 and the next release appears only in `upcoming_limits` (EC-LIM-01,
  EC-LIM-02, EC-LIM-04).
- Media: an empty path gives `text`, a newline-separated path gives a `carousel` with its cards
  in order, and a path to a file that does not exist gives `missing` (EC-MEDIA-01 to
  EC-MEDIA-03).
- All 30 briefs parse, and each has a budget.
- `case_01`: Boston video costs $72 for 12 orders, Boston text costs $72 for 8 orders. The
  uninstall snapshots are 3/25 and 1/25.

### Done when

The tests pass, and running `AsOfView` over all 537 requests raises no errors.

**Status (2026-12-13): done.** 89 tests pass (`test_store.py`, `test_briefs.py`, `test_asof.py`,
`test_data_tools.py`, plus the P0 tests). The sweep over all 537 requests checks 2,110 client
deliveries and finds exactly 68 upcoming limits, which matches the "next release" count in
`notes/decisions.md`. Additions beyond the task list: the view also refuses IDs outside the case
(`NotVisible`, which tools return as an error result), the Q2 and status rules are pure
functions in `asof.py` so they can be tested on synthetic rows, and `get_ad_limits` labels each
limit `current`, `superseded` or `upcoming`.

---

## P2. Calculators, guardrails and the output contract

**Goal:** all deterministic arithmetic and checking. Milestone **M0**.

### Tasks

- [x] `agent/tools/calc_tools.py`:
  - `compute_metrics(view, ad_id|scope_id|delivery_ids, metrics)` implements the §8 table and
    returns `{result_id, metrics: [{name, value, unit, status, sources}], pooled: bool}`.
    Result IDs (`calc_01`, `calc_02`, ...) are stored in a per-case `CalcLedger`.
  - `estimate_test(...)` implements the §10.2 formulas and also gets a `result_id`.
  - `project_block(view, ad_id, block_usd)` returns `floor(block_usd ÷ historical spend ×
    historical outcomes)` with status `projected` and a `result_id`, for requests that define
    this projection (EC-REQ-15).
  - Primary metrics use settled spend and outcomes (Q1), capacity caps use units × settled
    spend per outcome (Q3), and net value follows Q4.
- [x] `agent/guardrails.py`: `check_plan(plan, view, facts, ledger) -> list[Violation]`, covering
      every §9 rule. Each `Violation` has a `code`, `message`, `ad_id`, `scope_id` and the
      `binding_value`. Codes:

  | Code | Meaning |
  | --- | --- |
  | `INELIGIBLE_SCOPE` | The scope is not eligible for this case |
  | `NOT_CAMPAIGN_AD` | The ad is not a campaign ad in this campaign |
  | `OVER_SCOPE_CAP` | The allocations in a scope add up to more than its `max_spend_usd`. The cap is shared across ads (Q8, EC-ALLOC-10) |
  | `OVER_AD_LIMIT` | Above the **current** ad limit's `max_spend_usd` (§5.2 rule 4) |
  | `HARD_STOP` | The current ad limit, its remaining capacity, or the scope cap is 0 |
  | `OVER_BUDGET` | The allocations add up to more than the budget |
  | `UNALLOCATED_MISMATCH` | `unallocated_budget_usd` does not equal budget minus allocations |
  | `PRIMARY_NOT_CONFIRMED` | A funded pair's primary metric is not confirmed |
  | `SECONDARY_FAILS` | A funded pair's secondary metric misses the limit |
  | `SECONDARY_NOT_CONFIRMED` | A funded pair's secondary metric is not confirmed |
  | `UNKNOWN_SOURCE_ID` | A cited ID was never returned by a tool |
  | `MISSING_FEASIBILITY` | Test prices were given, but feasibility fields are missing |
  | `UNEXPECTED_FITS_DEADLINE` | `fits_deadline` is present with no result-needed-by date |
  | `NON_INTEGER_AMOUNT` | An allocation is not a whole-dollar amount |
  | `DUPLICATE_PAIR` | The same `(ad, scope)` appears twice in the allocations (EC-ALLOC-05) |
  | `DIRECTIVE_BREACH` | A structured directive is broken: single lead, maximum placements, fill to cap, reserve, or one complete block with no partial blocks (EC-REQ-09, EC-REQ-10, EC-REQ-15) |
  | `UNEXPECTED_FEASIBILITY` | Feasibility fields are present but the request gave no test prices (EC-TEST-02) |
  | `NEGATIVE_NET_VALUE` | **Warning only:** a funded pair has a `net_value` that is not positive. The agent must drop it or justify it (EC-MET-07) |
  | `NON_POSITIVE_AMOUNT` | An allocation is 0 or negative; leave the pair out instead (added in P2) |
  | `METRICS_COVERAGE` | **Warning only:** `decision_metrics` misses a delivered pair in an eligible scope, lists one twice, or lists a pair outside them (EV-R05; added in P2) |

- [x] `agent/models.py` (output part):
  - `Allocation`, `MetricEntry`, `SecondaryEntry`, `DecisionMetric` (optional `spend_usd` and
    `qualifying_outcomes`, which most gold entries carry),
    `CreativeRecommendation` (optional `reference`, `reason`, `source_id`),
    `AnalyzedComparison`, `ProposedComparison` (optional `estimated_cost_usd`,
    `available_for_test_usd`, `fits_budget`, `fits_deadline`, sample size and timing fields),
    `EvidenceRef`
  - `Plan`: the agent's submission, which also carries `calc_result_ids` for each number
  - `OutputRow`
- [x] `agent/io/csv_writer.py`: exact header, `csv.QUOTE_MINIMAL`, `lineterminator="\n"`, UTF-8,
      and `json.dumps(separators=(",", ":"), ensure_ascii=False)`.
- [x] `agent/validator.py`: contract checks plus business rules (§12), and a run-level
      `validate_file(path, requests_csv)`.
- [x] `main.py validate` wired up.

### Tests

- `tests/test_calc.py`: the `case_01` golden values ($6.00 and $9.00, 12% fails, 4% passes);
  both operators; a value exactly at the limit; zero denominators; pooling; cushion, per-$100,
  sensitivity, the block projection rounded down, and the Q3 capacity cap.
- `tests/test_estimate_test.py`: cost, availability, the per-arm minimum shortfall (sample
  `case_637` asks for this) and deadline arithmetic.
- `tests/test_guardrails.py`: one broken plan per violation code is rejected, and
  `NEGATIVE_NET_VALUE` comes back as a warning. The `case_01` sample plan passes. Also covered:
  a NULL scope cap, a scope cap of 0, the binding cap being the smallest of scope cap, current
  ad limit, capacity cap and budget, and caps that add up to less than the budget (EC-SCOPE-02,
  EC-SCOPE-03, EC-LIM-06, EC-ALLOC-01). Two ads in one scope that together exceed the shared
  scope cap are rejected (EC-ALLOC-10), a partial block under the block directive is rejected
  (EC-REQ-15), and a $0 budget with no allocations passes (EC-ALLOC-11).
- `tests/test_contract.py`: **M0.** All 37 `sample_output.csv` rows parse into `OutputRow` and
  pass the contract checks, and the writer reproduces their format.

### Done when

All tests pass and M0 holds.

**Status (2026-12-13): done, M0 holds.** 211 tests pass. `main.py validate` reports
`PASS: 37 rows, 0 failures, 0 warnings` on `sample_output.csv`, with business rules and
coverage. The pure calculator reproduces all 270 gold `decision_metrics` entries field by field.
Notes:

- Arithmetic lives in `agent/calc.py` (pure). `tools/calc_tools.py` wraps it with the
  `CalcLedger`, and `check_plan` calls it directly, so the guardrails recompute every number
  instead of trusting the plan. Limit comparisons use exact fractions (7 ÷ 50 × 100 is
  14.000000000000002 in floats).
- Extra tools: `sensitivity` (numerator or outcome changes, for "if one order were reversed")
  and a `tolerance_numerator` on secondary results (for "how many late orders could it
  tolerate"). `compute_metrics` on a pair returns `caps`, `rank_value` and a ready
  `decision_entry`.
- The `RequestFacts` models from P4 were defined here, because `check_plan` needs directives,
  test prices and value terms. P4 fills them by extraction.
- `check_plan(facts=None)` skips the directive and feasibility rules, since they need facts.
  The validator uses this on bare files. The agent loop always passes facts.
- The `CaseContext` (view, facts, ledger) in `agent/context.py` is what the calculator tools
  take. The data tools still take the view.
- Pooling treats a missing `measurement_definition` as compatible with any definition. Only
  two different non-null texts block pooling (one scored pair, case_161, has a null beside a
  return-reconciliation note).

---

## P3. LLM infrastructure

**Goal:** a single client wrapper that every model call goes through, with caching, fallback
and usage capture.

### Tasks

- [x] `agent/llm/client.py`, class `LLM`:
  - `async parse(role, system, messages, output_model, images=None) -> (obj, CallRecord)`, using
    `client.messages.parse`
  - `async step(role, system, messages, tools) -> (message, CallRecord)` for the agent loop
  - `model` and `output_config.effort` read per role from settings. Adaptive thinking. No
    sampling parameters
  - server-side fallback: `betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`.
    Check `stop_reason` (`refusal`, `max_tokens`) before using content
  - `cache_control` breakpoints after the system prompt and after the campaign block (§11.2)
  - streaming with `get_final_message()` for long agent turns. `max_tokens` around 16k for
    single-shot calls and 32k for agent turns
  - the SDK's built-in retries. Typed error handling, most specific first: `RateLimitError`,
    `APIStatusError`, `APIConnectionError`
- [x] `agent/llm/cache.py`: on-disk cache in `code/.cache/llm/` keyed by the SHA-256 of
      `(model, system, messages, tools, output schema, effort)`. A cache hit is logged with zero
      cost.
- [x] `agent/io/trace.py`:
  - `CallRecord(role, model, case_id, input_tokens, output_tokens, cache_creation_input_tokens,
    cache_read_input_tokens, batch, cache_hit, latency_ms, stop_reason, prompt_hash)`
  - append-only writes to `traces/usage.jsonl`, plus a `CaseTrace` per case
- [x] `agent/llm/prompts/`: plain-text prompt files with a version header. `prompts/VERSION` is
      included in the run manifest.
- [x] `agent/llm/batch.py`: submit, poll and collect through the Message Batches API, keyed by
      `custom_id = f"{role}:{case_id}"`. Used for `understand`, `inspect_media` and `judge`.

### Tests

- A unit test with a fake client checks that the cache key is stable and that usage is recorded.
- One live smoke call of about 1k tokens checks the credentials and the fallback headers.

### Done when

A smoke call is logged in `usage.jsonl` with all token fields, and repeating it is a cache hit.

**Status (2026-12-13): code is in; the live smoke is waiting on credentials.** 241 tests pass, including
a fake client that records every token field and treats the repeat call as a zero-cost
cache hit. `main.py smoke` is the live check (one call, cap 1024 tokens, then the same
call from disk). It was not run: this machine has no `ANTHROPIC_API_KEY` and
`~/.config/anthropic` has no profile. Notes:

- Calls go through `client.beta.messages`. Server-side fallback is a beta parameter
  (`fallbacks="default"` plus `server-side-fallback-2026-07-01`), so `parse` uses
  `beta.messages.parse`. `step` streams and finishes with `get_final_message`.
- The response-cache key is model, effort, system text, messages, tools and output schema.
  Prompt-cache TTL is not in the key. Hits keep the original token counts, `cache_hit`
  is true, and `cost_usd` is 0. Refusals and truncations are not cached. A refusal's
  fallback credit token is never copied into the trace or the error text.
- `max_tokens` is retried once at double the cap, up to 64k. A second truncation raises
  `TruncatedError` (the loop will treat that like running out of turns). `RefusalError`
  is the signal for a safe row.
- Tool choice is always `auto`. No sampling parameters are sent.
- `step` puts the second cache breakpoint on message 0, the campaign block. Pass
  `campaign_index=None` to skip it. `parse` does not add that breakpoint.
- Prompt files are versioned placeholders (`prompts/VERSION` is `1`). P4, P5, P6 and P7
  replace the bodies. `prompt_manifest()` is what the run manifest should record.
- Batch requests that are already cached are not submitted. `custom_id` is
  `{role}:{case_id}`. A batch result is cached, so a later `parse` of the same inputs
  is a hit.

---

## P4. Request understanding

**Goal:** turn the free-text `question` into checked `RequestFacts` (§6A).

### Tasks

- [x] `agent/models.py` (the models already exist from P2; extend them if extraction needs more): `RequestFacts`, `Ask(kind, description)`, `ValueTerm(ad_id, value_usd,
      published_on, effective_on)`, `TestPricing(per_arm_usd, one_time_fees_usd,
      min_per_arm_usd)`, `AllocationDirectives(single_lead, max_placements, named_markets,
      fill_to_cap, reserve_usd, single_block, other)`, `BlockQuote(ad_id, scope_id, block_usd)`
      for quoted block amounts, and a `projection_rule` text field.
  - `Ask.kind` values: `allocation`, `cushion_pp`, `per_100_spend`, `sensitivity`,
    `creative_brief`, `opening_test`, `explain_block`, `pending_candidate`,
    `peer_benchmark_check`, `language_check`, `projection` and `other`.
- [x] `prompts/understand.md`: general extraction instructions with two invented examples
      (no dataset text).
- [x] `agent/understand.py`: `async understand(req, brief, view) -> RequestFacts`. After
      extraction, checks that named ads belong to the campaign and named markets match scope
      dimensions, applies the dated-fact visibility check, and drops failures with a trace
      note.

### Tests

Run on all 37 samples. Spot-check 10 by hand against the question text: does every number and
date in the question appear in `RequestFacts`? Then a regression snapshot test stored in
`tests/fixtures/facts/`.

### Done when

At least 95% of the numbers and dates in the 37 questions are captured, and nothing fails
validation.

**Status (2026-12-13): done.** The 37 sample questions contain 14 standalone numbers or dollar
amounts and no dates. The Gemini Flash-Lite extraction captured all 14, and every case
validated. The snapshot is `tests/fixtures/facts/`. A future-dated value term is dropped and
noted as what would change the plan. A named ad, scope or market outside the case is dropped.
A dollar amount in the question that is not the budget column is noted, and `budget_usd` is
left as it is. Unknown ask kinds become `other`. An empty collection sent as null becomes an
empty list.

---

## P5. Agent loop (minimum version)

**Goal:** a complete Claude agent that investigates, decides, calls `check_plan` and submits.
Milestone **M1**.

### Tasks

- [x] `agent/tools/registry.py`: tool specs with `strict: true`, `additionalProperties: false`
      and descriptions that say when to use each tool. A dispatcher maps a `tool_use` block to a
      function. Errors come back as `tool_result` with `is_error: true`. Tools are listed in a
      fixed order to keep the cache prefix stable.
- [x] `agent/tools/plan_tools.py`: `check_plan` returns violations or `"OK"`. `submit_plan`
      stores the `Plan` and ends the loop.
- [x] `prompts/agent_system.md`: the general rules from §6C. It includes the output-field guide
      excerpt and objective semantics, and the instruction to quote only numbers that carry a
      `calc_` result ID. It also tells the agent to report a `decision_metrics` entry for every
      delivered pair in an eligible scope, funded or not, and none for ineligible scopes, and
      to cite the request's `case_id` for the budget and the secondary limit (`EV-R05`).
- [x] `agent/orchestrator.py` builds the seeded evidence (§6B). The overview is a compact table,
      one line per delivery. The campaign block is cached and the case block follows it.
- [x] `agent/agent_loop.py`: the manual loop. It allows parallel tool calls, returns all results
      in one user message, stops at 12 turns with a final request to submit, and records turns
      in `CaseTrace`.
- [x] `agent/reconcile.py`: every numeric field in the plan must match its cited `calc_` result
      within ±0.005 after rounding. Every evidence ID must be in `view.seen_ids`. Errors go back
      as a correction message, for at most 2 rounds. After that comes the last-resort cut
      (§6D.3), which flags the row.
- [x] Assemble the plan into an `OutputRow`. Allocations, metrics and feasibility values are
      copied from the plan after reconciliation. `unallocated_budget_usd` is recomputed.
- [x] `orchestrator.run(requests, mode)`: an asyncio semaphore, cases sorted by `campaign_id`,
      incremental CSV writing with resume support (skip cases already written), and a run
      manifest.
- [x] `main.py run-one --case <id> --requests <csv>` and `main.py run`.

### Tests

- A fake-LLM test drives the loop with scripted tool calls: violations come back, and
  `submit_plan` ends the loop.
- Live run on 3 samples covering different objectives: `case_01`, one net-value case and the
  max-outcomes case.

### Done when (**M1**)

The 3 samples produce rows that pass `validate`. Their traces show the tool calls, and the cost
per case is logged.

**Status (2026-12-13): done.** Live run on the default free profile (Gemini Flash-Lite):
`case_01` (cost per outcome) 3 turns, `case_12` (net value) 7 turns, `case_03` (max outcomes)
5 turns, all accepted; `main.py validate` passes the 3 rows with 0 failures and 0 warnings.
Traces in `code/traces/<case_id>.json` hold every turn, tool call, result and review, and
`run-one` prints tokens and cost per case ($0 on the free tier). `case_01` matches the worked
plan's allocations exactly; `case_12` splits one scope across two ads and `case_03` funds
$64 where the worked plan funds $73; evidence references are thinner than the worked plans.
Those are P8 calibration work.

Changes beyond the task list, from the live runs: Gemini drops null fields from function
arguments, so `parse_plan` treats a missing required-but-nullable field as null and ignores
the plan's `unallocated_budget_usd` (recomputed on output); a matched decision metric is
replaced by the calculator's entry; `compute_all_pairs` computes every delivered eligible
pair in one call (the model otherwise spent a turn per pair); and when turns run out, the
last plan sent to `check_plan` is reviewed in place of a submission. `estimate_test` is
already wired into the registry (listed under P6). Numbers inside free text (rationale,
findings) are not reconciled here; the P7 evaluator checks them.

---

## P6. Creative and comparison tools

**Goal:** vision-based creative inspection and A/B analysis (§10, §13).

### Tasks

- [x] `agent/creative/frames.py`: `extract_frames(mp4_path, timestamps_ms) -> list[(ms, png_bytes)]`
      using `imageio_ffmpeg.get_ffmpeg_exe()` in a subprocess (`-ss <t> -frames:v 1`). Frames are
      resized to 768 px or less on the long side and cached on disk in `code/.cache/frames/`.
- [x] Choose frame timestamps: segment boundaries and midpoints for the delivery, the opening
      (0, 1.5 and 3 s), the end card (duration − 0.5 s, via `ffprobe`-equivalent metadata), and
      any `window_ms` the agent asks for.
- [x] `agent/creative/inspector.py`: `inspect(ad, focus, window_ms=None) -> CreativeReading`.
  - The inspector branches on media type:
    - `text`: no vision call; the reading comes from the copy and CTA
    - `missing`: the reading says visual details are unavailable
  - Images go in as base64 `image` blocks.
  - A carousel's cards all go into a single call, labeled `card 1..n`, and references cite the
    card number (EC-MEDIA-02).
  - NULL copy or CTA is passed as `null`, never filled in (EC-MEDIA-04).
  - Video frames go in with a `t=00:03.000` label before each one.
  - The output has `elements`, `on_image_text`, `scene_timeline: [{start_ms, end_ms,
    description}]` and `notable_details`.
  - Readings are cached per `(media_path, focus, timestamps)`.
- [x] `agent/tools/creative_tools.py`: `get_creative`, `get_video_segments` (adds retention and
      CTA clicks per segment) and `inspect_media`.
- [x] `agent/tools/ab_tools.py`: `get_ab_test` and `analyze_ab_test`. Per-arm pooled metrics come
      from the calculator. Varied and held-fixed lists come from the cached `ab_text` structured
      call. `isolates_single_element` is the model's judgment, with a reason.
- [x] Wire `estimate_test` into the registry. Update the system prompt with the rules for when to
      use creative and A/B tools.
- [x] Optional pre-warm: batch-inspect all 88 media files with a general focus, so that runtime
      inspections are mostly cache hits.

### Tests

- Frame extraction on 2 videos returns the expected number of PNGs. A timestamp beyond the end
  of the video is clamped (EC-MEDIA-06).
- A carousel ad produces one vision call carrying all its cards in order. A text-only ad makes
  no vision call. Two ads sharing a media file reuse the cached reading (EC-MEDIA-01,
  EC-MEDIA-02, EC-MEDIA-10).
- The `case_01` video reading mentions the phone shot and "Order ahead" around 00:03–00:04,
  matching the sample's `video-segment_02` reference.
- `analyze_ab_test("ab-test_01")` gives arm metrics that match the sample finding: video $6 with
  12% uninstalls, text $9 with 4%.

### Done when

The samples that need creative or A/B evidence (`case_01`, `case_09`, `case_17`, `case_33` and
the opening-test cases) produce comparisons and creative recommendations that cite real IDs and
timestamps.

**Status (2026-12-13): done.** The tools, prompts and tests were already in the tree when this
phase was picked up; the unit suite is 321 passed. Two deliberate differences from the task
list: a reading is cached by file hash and frame offsets, not by the agent's focus, so one
vision call serves every ad that shares the file (the free vision tier is about 20 requests a
day); and `main.py prewarm-media` walks files one at a time rather than through Message
Batches, which stay on the Anthropic path. Duration comes from decoding the stream, not a
separate ffprobe binary. `analyze_ab_test("ab-test_01")` matches the worked finding (video $6
with 12% uninstalls, text $9 with 4%). The same video's live reading quotes the on-screen
order-ahead line on the phone scene around 00:02–00:04 and cites that range.

Live rows on the default Gemini profile: `case_01` analyzed `ab-test_01` and cites
`video-segment_02` at 00:03–00:04; `case_09` and `case_17` accepted with creative lines that
cite real ad ids (`case_17` quotes the live line and cites the ad limit); `case_33` inspected
two ads and proposed a priced test; opening-test cases `case_32`, `case_34` and `case_637`
accepted with a proposed or analyzed comparison. `case_636` was cut: the model kept allocating
$10 against a fill-to-cap of $90, so the last-resort cut left the budget unallocated. The
proposed test and its `estimate_test` fields are still on the row; the creative line does not
cite an ad id. Matching the worked plans more closely is P8.

---

## P7. Evaluator

**Goal:** one verdict per case across evidence, reasoning and decision (§14). Milestone **M2**.
[evals.md](evals.md) is the specification for every task below: check IDs, severities, the
judge rubric, verdict rules and output formats.

### Tasks

- [x] Independence: nothing under `evaluation/` imports from `agent/`. An `ast`-based test
      enforces it (EC-EVAL-01).
- [x] `evaluation/checks/contract.py`: the `EV-C` checks, re-implemented without the agent's
      models or validator.
- [x] `evaluation/checks/recompute.py`: an independent re-implementation of the snapshot choice,
      status labels, current-limit rule, binding caps and metrics using plain SQL, producing
      the candidate table in evals.md section 4.3. Its output for the 37 samples is stored in
      `tests/fixtures/recompute/` as a regression snapshot.
- [x] `evaluation/checks/evidence.py`:
  - brief retrieved (a trace check)
  - cited IDs belong to the case's scopes or campaign and were reported on or before the cutoff
  - required sources referenced: an A/B test on a funded scope; an ad limit on a funded pair
- [x] `evaluation/checks/reasoning.py`: metric values and statuses match the recomputation;
      pooling is valid; test cost and timing arithmetic is correct.
- [x] `evaluation/checks/decision.py`: eligibility, caps, budget, secondary limit, no pending
      result funded, directives followed, safety net not used, and the ranking follows the
      objective. A deviation is allowed only when the rationale gives a reason, which the judge
      checks.
- [x] `evaluation/checks/trace.py`: the `EV-T` checks. The trace exists, the last `check_plan`
      returned OK, reconciliation passed, turn limit and stop reasons, ask coverage, extraction
      capture, A/B tests fetched, and media inspected before a visual claim.
- [x] Metric coverage (`EV-R05`, WARN): the metric-entry pairs equal the delivered pairs in
      eligible scopes.
- [x] Modes in `evaluation/main.py`: `scored`, `sample` (writes `sample_evaluation.md`) and `gold`
      (no traces, so `EV-T*`, `EV-E01` and `EV-E05` are skipped).
- [x] `evaluation/baseline.py`: the simple rule planner used as a reference.
- [x] `evaluation/judge.py` with `prompts/judge_rubric.md`: a structured `Verdict` with scores
      from 1 to 5 for faithfulness, creative reasoning, test design, completeness and objective
      fit, each with a reason. Its input is the case trace summary, the cited records with their
      values, the output row, `RequestFacts.asks` and the baseline difference.
- [x] `evaluation/main.py`: combines the layers into `PASS`, `WARN` or `FAIL` (§14.1–14.3) and
      writes `evaluation/evaluation.md`: summary counts, the top failure codes, then one section
      per case with the verdict, reasons and trace step references.
- [x] `evaluation/calibrate.py`: compares the agent's sample rows with `sample_output.csv`.
      Measures allocation pair precision and recall, amount mean absolute error, unallocated
      difference, metric and status agreement, evidence ID recall, and comparison status and ID
      match. Writes `evaluation/calibration.md`.
- [x] `evaluation/meta_eval.py`, writing `evaluation/meta_eval.md` (evals.md section 9):
  - **Gold pass:** the 37 gold rows in `gold` mode get no deterministic FAIL and at most 3 judge
    WARN verdicts.
  - **Mutation suite:** the 29 mutations M01–M29 (cap breach, ineligible scope, peer ad, over
    budget, unallocated mismatch, fractional amount, duplicate pair, pending pair funded,
    flipped `meets_limit`, reversed operator, wrong primary value, pending relabeled confirmed,
    ID from after the cutoff, invented ID, another case's scope, wrong test cost, unexpected
    `fits_deadline`, superseded limit, wrong arm ID, missing comparison, missing test, timestamp
    past the video end, contradicting rationale, missing metric pair, unexplained unallocated
    money, swapped header, CRLF, shared scope cap exceeded, partial block). Every mutant gets its expected verdict and code. The
    judge-dependent mutants M21 and M23 run three times and pass on two of three.
  - **Seeded-bug test:** patch a copy of the agent's snapshot choice (earliest instead of latest)
    and current-limit rule (latest `reported_on` regardless of `effective_on`), then confirm
    `EV-R01`/`EV-R03` and `EV-D03` flag every affected case.
  - **Judge stability:** 20 cases judged twice, scores within 1 point in at least 90% of pairs.
  - **No-trace and fallback rows:** a missing trace gives FAIL (`EV-T01`), a fallback row gives
    FAIL (`EV-D16`), a safety-net row gives WARN (`EV-D15`).
- [x] `main.py usage-report`: aggregates `usage.jsonl` for a run ID into
      `evaluation/usage_report.md`. Includes providers and models, number of calls, input and
      output tokens (cache reads and writes shown separately), total tokens, average tokens per
      request, estimated cost and cost per request (divided by the run's request count), a
      breakdown per model and per role, and overall totals. The judge is shown separately.

### Done when (**M2**)

`meta_eval.md` shows the gold pass, all 29 mutations, the seeded-bug test and judge stability
passing, and `sample_evaluation.md` and `calibration.md` are generated for the 37 samples.

Status: deterministic gold (0 FAIL), mutations M01–M22 and M24–M29, both seeded bugs,
no-trace, fallback and safety-net pass. M23 passed 3 of 3 judge repeats. The configured
judge model raised WARN on 24 of 37 gold rows and stayed within 1 point on 5 of 20 repeat
pairs, so those two bars are not met. Sample evaluation and calibration cover all 37
samples; 10 have an agent row and 27 are marked not run.

Review 2026-12-13: false positives on gold fixed (EV-R07/R08 keyword checks, EV-R10 derived
figures, EV-D12 scope-cap room), and absent rows are no longer sent to the judge. Judge: the packet
now gives plan lines, markets and derived figures, and a low score must quote the row. After
that, the live judge run gave stability 20/20 (met), M23 3/3, and gold WARN 14/37 (limit 3, not
met). Later verdict fixes per evals.md 5.2–5.4 (per-criterion quotes, N/A test and creative criteria,
recomputed figures override a faithfulness misread, nullable score) bring the 25 tuning gold
rows from 12 to 8 WARN when re-scored from the judge cache. The full judge meta-eval reruns after the free-tier reset.
The gold WARN bar remains open: the free judge model misreads dense recomputed tables.

---

## P8. Calibration and prompt iteration

**Goal:** better plan quality, measured on samples the prompts were not tuned on. Milestone
**M3**.

### Tasks

- [x] Split the samples into about 25 for tuning and about 12 held out. The held-out set includes
      at least one `net_value` case and one `>=` operator case, holds the only
      `max_confirmed_outcomes` sample, and is stratified by objective. Any sample used as a
      prompt example is excluded from both sets. Fix the split in `code/notes/split.json`
      before the first round, and do not inspect the held-out set during tuning.
- [x] Build the 13 synthetic fixtures `SYN-01`–`SYN-13` (evals.md section 11) in
      `tests/fixtures/synthetic/`. Each is a real sample request with changed columns or an
      earlier `as_of`, plus a hand-written expected result. They cover the `unavailable`,
      `partial_window` and `projected` statuses, `fits_deadline`, incentive costs, a blank
      outcome value, a next-release limit taking effect, a value exactly at the limit, a small
      budget, an all-pending case and a block booking with a projection. Run them as evaluator unit tests and as agent runs.
      Status: `scripts/build_synthetic.py` writes them; `tests/test_synthetic.py` checks each
      against the agent calculator and the evaluator recompute (and the baseline planner for
      plan-level ones). Agent runs on them are still to do.
- [ ] Loop: run the tuning set, read `calibration.md` and the failing traces, change one prompt
      or tool description at a time, and re-run. Record each round in `code/notes/iterations.md`
      with the change, the scores and the cost.
      Status (2026-12-13): rounds 0–5 done and prompts frozen at version 2. Tuning set 25 PASS /
      0 WARN with the judge. Held-out set: every target met (pair F1 1.000, exact amounts 100%,
      evidence recall 0.948); the 3 WARNs were evaluator errors, now fixed: 12 PASS / 0 WARN,
      mean judge 4.95 (notes/iterations.md, "Freeze and held-out run"). M3 met.
      Earlier status: rounds 0–2 done (notes/iterations.md). Tuning-set baseline on OpenAI gpt-6.1-terra:
      16 PASS / 9 WARN / 0 FAIL, pair F1 0.952, $0.87. After the single_lead fix: 18 PASS / 7 WARN /
      0 FAIL, pair F1 1.000. Judge not yet run on the tuning rows.
- [ ] Focus areas:
  - pending versus confirmed handling
  - binding caps and directives
  - comparison findings that report both metrics
  - creative citations with timestamps
  - test feasibility fields
  - empty allocations when nothing is supported
- [x] `net_value` and `max_confirmed_outcomes` have few samples (2 and 1), so write 3 or 4
      synthetic unit tests per objective for the guardrails and calculator. Have the judge
      review 10 scored cases of each type with no gold answer.
      Status: `tests/test_objectives.py` (7 tests) plus SYN-03/04/05/11. The judge review of
      scored cases is still to do (free-tier quota).
- [ ] Optional, needs your approval because it costs money: `compare_models.py` runs the
      held-out set under different models or effort levels and writes a quality versus cost
      table for the README.

### Targets (held-out set)

| Metric | Target |
| --- | --- |
| Rows passing `validate` | 100% |
| Deterministic `FAIL` verdicts | 0 |
| Allocation pair F1 against the samples | ≥ 0.85 |
| Unallocated difference | ≤ $5 on ≥ 85% of cases |
| Metric value agreement on shared pairs | ≥ 95% |
| Evidence ID recall | ≥ 0.7 |
| Mean judge score | ≥ 4.0 / 5 |

### Done when (**M3**)

The targets are met, or the gap and its cause are written down. The prompts are frozen, and
`prompts/VERSION` is bumped.

---

## P9. Full scored run

**Goal:** a submittable `output.csv` together with its evaluation and usage reports. Milestone
**M4**.

### Tasks

- [ ] Pre-flight:
  - all tests green
  - `test_no_hardcoding` passes
  - a fresh run ID
  - the response cache is either cleared or kept on purpose, with the choice noted in the
    README
  - the price table is checked against the current Anthropic price list
- [ ] Optional: pre-warm the creative inspections through batch.
- [ ] `uv run --project code python code/main.py run --requests dataset/marketing_requests.csv --out output.csv`.
      The run can resume. Watch the error rate and the cost per case for the first 30 cases, and
      stop if the cost is more than 1.5× the estimate.
- [ ] `main.py validate --out output.csv`: 500 records, every `case_id` appears once, the exact
      header, UTF-8, LF line endings, compact JSON.
- [ ] `main.py eval --out output.csv` writes `evaluation/evaluation.md` with one verdict per
      scored case.
- [ ] `main.py usage-report --run <id>` writes `evaluation/usage_report.md` for this run.
- [ ] Run-level checks (evals.md section 10):
  - `EV-RUN-08`: the number of LLM calls in `usage.jsonl` for the run equals the call records
    across the traces, with response-cache hits listed separately
  - `EV-RUN-12`: the SHA-256 of `output.csv` is written to the run manifest when the run
    finishes, and `eval` checks that the file still matches it
- [ ] If a case fails, fix the code or prompt and re-run those cases through the pipeline, then
      regenerate the reports. Never edit `output.csv` by hand. Any re-run must keep the usage
      report consistent, either with one combined ledger for the final run or by re-running the
      whole set.

### Done when (**M4**)

`validate` passes, every case has a verdict, there are no deterministic `FAIL` verdicts or each
one is explained, and the usage report matches the run.

---

## P10. Packaging and submission

**Goal:** upload-ready files. Milestone **M5**.

### Tasks

- [ ] `code/README.md` covers:
  - setup with `uv sync --project code` and `ant auth login` (or `ANTHROPIC_API_KEY`)
  - the one command that reproduces `output.csv`
  - the approach, with links to the architecture document and to where AI is used
  - how comparison results are used
  - how the evaluator reviews decisions
  - model costs and nondeterminism
  - model comparison results, if run
- [ ] Copy the scored traces into `code/traces/`. Run the secret scan (`EV-RUN-10`) over the
      traces, reports and `output.csv`.
- [ ] Re-check `EV-RUN-12` on the exact `output.csv` being uploaded: its hash must match the run
      manifest, which proves it was not edited by hand.
- [ ] Stage `submission-stage/` with the contents of `code/`, excluding `.venv/`, `.cache/`,
      `__pycache__/`, `dataset/` and `.env`. Then `cd submission-stage && zip -r ../code.zip .`.
      Inspect the listing, unzip into a temporary folder, check the README, entry point and
      lockfile, and do a quick reproduce check with `run-one` on one sample.
- [ ] `agent-trace.zip` per `agent_trace_instructions.md`. Then
      `python3 -m zipfile -c chat_transcript.zip log.txt agent-trace.zip` and check the listing.
- [ ] Final `log.txt` check: a session-start entry, a dated entry for every turn with all four
      section labels, and no leftover placeholders.
- [ ] Upload through the HackerRank challenge page, or through Orchestrate MCP-assisted upload.
      The deadline and slots must be confirmed on the official December challenge page. Results
      are announced on 2026-12-15, according to the challenge brief.
- [ ] Interview prep, in `code/notes/interview.md`: key design decisions (the agent decides and
      code checks; cutoff enforcement; reconciliation), trade-offs, evaluator design, cost
      figures and how AI was used during development.

### Done when (**M5**)

The three files are built, checked and ready to upload.

---

## 11. Dependencies between phases

```text
P0 ─► P1 ─► P2 ──────────────► P5 ─► P6 ─► P8 ─► P9 ─► P10
            │                  ▲      │      ▲
            └─► P3 ─► P4 ──────┘      └─► P7 ┘
```

- P3 and P4 can run alongside P2.
- P7's deterministic checks can start right after P2. Its judge needs P3.
- P8 needs P5, P6 and P7.

---

## 12. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| The agent quotes numbers that don't match the calculator | Reconciliation by `calc_` ID, correction rounds, and an evaluator recomputation check |
| The agent funds pending or ineligible pairs | `check_plan` hard rules, plus the last-resort cut, which is flagged |
| Cost overrun on the full run | Cost guard on the first 30 cases, prompt caching grouped by campaign, the response cache, batch for single-shot roles, and the turn limit |
| The open-question rules (Q1–Q8) are wrong | Settled from samples in P0 with measured evidence (`notes/decisions.md`), checked by calibration in P8, and listed in the README. Q3 rests on a single non-zero case, and Q1 and Q7 never change a value in this dataset |
| A superseded or future-effective ad limit gets applied | `current_limit()` is the only source for caps in `check_plan`. A unit test uses the three-step limit sequence (EC-LIM-01, EC-LIM-02) |
| Carousel or text-only ads break creative inspection | The media loader distinguishes the types, and there is a test for each (EC-MEDIA-01, EC-MEDIA-02) |
| Prompts over-fit to the samples | Held-out split fixed in `split.json`, no sample text in prompts, and `test_no_hardcoding` |
| The evaluator shares a bug with the agent, or misses broken plans | No imports from `agent/`, the seeded-bug test, and the 29-mutation suite (evals.md section 9) |
| The samples lack some statuses, `fits_deadline` and incentive costs | Synthetic fixtures `SYN-01`–`SYN-13` (evals.md section 11) |
| Video frames miss the key moment | Frames at segment boundaries plus the opening and end card, and agent-requested windows |
| Rate limits during the full run | Concurrency limit, SDK retries, and a resumable writer |
| Nondeterminism between runs | Deterministic numbers and guardrails, the response cache, and a run manifest. Documented in the README |
| Model refusal | Server-side fallback and `stop_reason` checks. A failed case gets a guardrail-safe empty-allocation row with the reason, which the evaluator flags |

---

## 13. Shorter path if time runs short

If the deadline is close, build in this order and stop when time runs out:

1. P0–P2, P3, P5 using only data and calculator tools, then validate.
2. P7: deterministic checks plus the judge, and `usage-report`.
3. P9 full run.
4. P6 creative and A/B tools, then re-run.
5. P8 prompt iteration, then re-run.
6. Optional model comparison.

Steps 1 to 3 already satisfy every hard requirement: valid output, an evaluation workflow, a
usage report, and an LLM agent. Steps 4 and 5 improve the scores.
