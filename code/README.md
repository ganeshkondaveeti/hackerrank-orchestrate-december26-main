# Campaign Budget Allocation Agent

An LLM agent that decides, for each marketing request, which ads to fund, where, and how much. It
uses the client's primary metric, the secondary limit, the remaining budget, completed A/B
comparisons and the creatives, with only the evidence visible at the request's `as_of` date. An
independent evaluator reviews every decision.

Design detail: [architecture.md](architecture.md). Evaluator specification: [evals.md](evals.md).
Edge cases: [edge-case.md](edge-case.md). Decisions on the open questions:
[notes/decisions.md](notes/decisions.md). Prompt iterations and the frozen-prompt record:
[notes/iterations.md](notes/iterations.md).

## Layout

```text
code/
├── main.py                 # CLI: run, run-one, validate, eval, calibrate, usage-report, ...
├── agent/                  # the agent: data layer, calculator, guardrails, tools, LLM layer, prompts
│   └── llm/prompts/        # frozen prompts (VERSION = 2)
├── evaluation/             # the evaluator (imports nothing from agent/) and its reports
│   ├── evaluation.md       # one verdict per scored case (submitted run)
│   └── usage_report.md     # calls, tokens and cost for the run that produced output.csv
├── traces/                 # one JSON trace per case, runs/<run_id>.json manifests, usage.jsonl
├── tests/                  # pytest suite (405 tests)
├── notes/ scripts/         # decisions, data profile, held-out split, helper scripts
├── settings.example.toml   # defaults (no secrets); settings.toml may override
└── pyproject.toml, uv.lock # Python 3.13, managed with uv
```

## Setup

1. Put this folder at `code/` inside the challenge checkout, so that `../dataset/` holds the
   kickoff inputs (the paths in `settings.example.toml` are relative to `code/`).
2. Install [uv](https://docs.astral.sh/uv/) and Python 3.13, then from the repository root:

   ```bash
   uv sync --project code
   ```

3. Create `.env` in the repository root (the app loads it at startup; never commit it). The
   submitted run used OpenAI:

   ```bash
   LLM_PROVIDER=openai
   OPENAI_API_KEY=<your key>
   OPENAI_MODEL=gpt-6.1-terra
   OPENAI_VISION_MODEL=gpt-6.1-terra
   ```

   Anthropic (`settings.anthropic.toml`, `ANTHROPIC_API_KEY`), Gemini and Groq profiles are also
   supported; see `settings.example.toml`.

## Reproduce `output.csv`

From the repository root:

```bash
CAA__run__concurrency=4 uv run --project code python code/main.py run \
  --requests dataset/marketing_requests.csv --out output.csv
```

The run resumes: cases already in `output.csv` are skipped (`--no-resume` starts over). It writes
a trace per case to `code/traces/`, appends every model call to `code/traces/usage.jsonl`, and
writes `code/traces/runs/<run_id>.json` with the code and prompt hashes, settings and the SHA-256
of `output.csv`. Then:

```bash
uv run --project code python code/main.py validate --out output.csv --requests dataset/marketing_requests.csv
uv run --project code python code/main.py eval --out output.csv --judge --judge-run <run_id>
uv run --project code python code/main.py usage-report --run <run_id> --requests dataset/marketing_requests.csv
```

`run --replace case_a,case_b --run-id <run_id>` re-runs named cases after a code fix and puts
their rows in place; it continues that run's ledger and manifest and moves the superseded traces
to `traces/superseded/<run_id>/`.

If a corporate proxy inspects TLS (`CERTIFICATE_VERIFY_FAILED`), point Python at a bundle that
trusts it, for example one exported from the macOS keychain: `SSL_CERT_FILE=/path/to/bundle.pem`.

## How it works

Per case (architecture §6):

1. **Understand** (LLM, structured output): asks, named ads and markets, value terms, test prices,
   dates and directives. Deterministic code then drops anything the case cannot support (ads
   outside the campaign, scopes outside the case, terms not yet visible) and, when the question
   states no test price, takes one from a signed ad-limit record that states a single per-arm
   price and fee.
2. **Evidence**: an `AsOfView` enforces the cutoff: only records reported by `as_of`, current
   limits only, pending results kept pending.
3. **Agent loop** (LLM with tools): data readers, a deterministic calculator (`compute_metrics`,
   caps, pooled arms, `estimate_test`), A/B comparison tools, and creative inspection of copy,
   images and video frames. The agent submits a plan.
4. **Guardrails and reconciliation** (deterministic): `check_plan` enforces budget, caps, hard
   stops, eligibility, the secondary limit, no funding of pending or unconfirmed results, and
   the request's directives. Every number in the plan must match a calculator result by ID.
   Violations go back to the agent for up to two correction rounds; a last-resort cut keeps the
   row safe and is flagged in the trace.

**Comparison results.** `analyze_ab_test` pools each arm's metrics with the calculator and
extracts what was varied and held fixed. The agent credits a creative element only when the test
isolates it (audience, placement and offer held fixed; one element changed), reports both metrics
per arm, and keeps pending arms pending. When more evidence would change the decision, it
proposes a test with arms, varied and held-fixed lists and a decision rule on both metrics; when
prices or a result date are given, `estimate_test` computes cost, money left after the rollout,
`fits_budget` and `fits_deadline`.

**Evaluator** (`evaluation/`, independent of `agent/`): recomputes metrics, caps, eligibility and
test arithmetic from the raw tables; checks evidence visibility and coverage, decision rules,
directives and the output contract; adds an LLM judge (faithfulness, creative reasoning, test
design, completeness, objective fit) with frames attached for video claims; and compares against
a rule-based baseline as a signal only. Its own checks are tested by a gold set, a seeded-bug
test and a mutation suite (`eval --meta`).

## Submitted run

- Run `20261213T082651Z-d322f2`, OpenAI `gpt-6.1-terra`, prompts version 2 (frozen before the
  held-out cases were inspected). 500 rows, all accepted, none failed. A replacement pass re-ran
  4 cases after the test-price fix (recorded in the manifest's `passes`).
- `validate`: PASS (500 rows, 0 failures, 0 warnings). Evaluation: 361 PASS, 139 WARN, 0 FAIL;
  mean judge score 4.84.
- Cost: $11.45 in total ($8.67 agent pipeline, $2.78 judge), about $0.023 per request; see
  `evaluation/usage_report.md`.

## Reproducibility and cost

- Numbers, caps, guardrails and the output writer are deterministic. The model's choices and
  wording are not: a fresh run can differ in rationale text and, in close cases, in the plan.
- The on-disk response cache (`code/.cache/`) was kept during development and the submitted run
  on purpose (no scored case was in it; it mainly reused media readings). It is not included in
  this archive, so a reproduction makes fresh calls; expect about $9 for the agent and $3 for the
  judge with the model above.
- Prices in `settings.example.toml` were checked on 2026-12-12.

## Tests

```bash
uv run --project code pytest -q
```

`tests/test_no_hardcoding.py` checks that no dataset IDs or brand names appear in `agent/` or the
prompts.
