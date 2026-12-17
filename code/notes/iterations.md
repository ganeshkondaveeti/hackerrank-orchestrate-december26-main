# P8 iterations

Tuning set and held-out set: `notes/split.json` (25 / 12). Held-out rows, traces and judge
verdicts are not read during tuning. Each round changes one prompt, tool description or rule,
then reruns the cases it targets. Scores come from `main.py eval --mode sample` (deterministic
layers; no judge unless stated). Cost is free-tier Gemini calls, so it is given in calls.

## Round 0 — 2026-12-13: fixes waiting from P6/P7, then fill-to-cap

Cases: case_33, case_636 (tuning). Models: gemini-3.5-flash-lite / gemini-3.1-flash-lite.

| Step | Change | case_33 | case_636 | Calls |
| --- | --- | --- | --- | --- |
| 0a | Rerun after the P6 guardrail that rejects invented test prices and deadlines | WARN (EV-D12: $10 left with room, "scope cap" misread) | FAIL: contract EV-C06, fallback row | ~22 |
| 0b | Bug: after a cut, `_refresh_tests` copied the tool's `arms` count over the comparison's arm names. Now copies only feasibility and timing figures; the test revalidates the plan | — | FAIL: the turn limit was reached and the cut left $0 (EV-T02, EV-T04, EV-D14) | ~13 |
| 0c | Tool output: `compute_all_pairs` gains `how_to_read`, saying `pair_cap_usd` is new money and past spend is not subtracted. `check_plan`: a stale test figure now names the estimate for the plan's own rollout and its figures, instead of the latest one created (the ledger re-returns old results for repeated inputs) | PASS, same pairs and amounts as the baseline, 7 turns | PASS, same pairs and amounts as the baseline, 10 turns | ~17 |

Diagnosis for 0c: in case_636 the agent read "ad limit $90" as a lifetime cap and gave $10
("to reach its 90 USD limit"). It went back and forth between $10 and $90 because one error said
to fill to the cap and the other pointed at the $10 estimate. case_33 left $10 for the same
reason.

## Round 1 — 2026-12-13: tuning-set baseline on OpenAI

Provider switched to OpenAI (`LLM_PROVIDER=openai`, gpt-6.1-terra for every role, Responses API,
concurrency 4, cost guard $0.50/case after 5 cases). Prompts as of round 0.

| Metric (25 tuning cases) | Result |
| --- | --- |
| Accepted / cut / fallback | 25 / 0 / 0, 3–5 turns each |
| Verdicts | 16 PASS, 9 WARN, 0 FAIL |
| validate | PASS, 0 failures, 4 warnings (EV-C10 rationale length) |
| Pair F1 / exact amounts | 0.952 / 100% on shared pairs |
| Unallocated within $5 | 96% |
| Metric value and status agreement | 100% / 100% |
| Evidence recall / precision | 0.957 / 0.834 |
| Cost | $0.869, 1.14M tokens (about $0.035 per case) |

Misses: case_09 (ad_38 funded in both markets, gold uses ad_40 in one) and case_16 ($134 left
unallocated). Both came from `understand` setting `directives.single_lead` true; the guardrail
then forbade a second ad.

## Round 2 — 2026-12-13: single_lead definition (understand.md)

Change: single_lead is true only when the whole plan is limited to one ad; false for a choice in
each market, independently priced markets, one ad named for one booking among several, or a
placement limit. Example 2 had mapped "Fund at most one placement" to single_lead; it now maps it to
max_placements 1.

Rerun of the four cases where single_lead was set: case_06 and case_32 still true, case_09 and
case_16 now false; all four match gold exactly. Cost $0.087.

| Metric (25 tuning cases, current traces) | Result |
| --- | --- |
| Verdicts | 18 PASS, 7 WARN, 0 FAIL |
| Pair F1 / exact amounts | 1.000 / 100% |
| Unallocated within $5 | 100% |
| Evidence recall | 0.966 |

Remaining WARNs: EV-C10 rationale over 600 characters (case_17, 18, 29, 33), EV-T06 an ask not
answered in the rationale (case_01 pending candidate, case_34 per-$100 figure), EV-R10 a $50
figure in case_636's rationale. The judge has not been run on these rows yet.

## Round 3 — 2026-12-13: judge on the tuning rows (no prompt change)

The judge (gpt-6.1-terra, effort low) ran once per tuning case on the round-2 agent rows from the
traces: 25 calls, 90,954 input / 18,014 output tokens, about $0.18. The report is not committed;
the judge cache in `.cache/judge` re-renders it at no cost.

| Metric (25 tuning cases) | Result |
| --- | --- |
| Verdicts with judge | 17 PASS, 8 WARN, 0 FAIL (judge added case_12) |
| Mean judge score | 4.48 / 5 over 105 applicable scores (target ≥ 4.0: met) |
| By criterion | faithfulness 4.40 · creative_reasoning 4.38 (16) · test_design 3.29 (14) · completeness 4.76 · objective_fit 5.00 |

What the low scores say:

- **test_design is the weak criterion.** 12 of 14 proposed tests scored 3 for one reason: the
  test does not say what it costs or when it can run against the request's budget and deadline.
  This includes case_636 and case_637, whose briefs set a deadline.
- **case_12 (judge WARN, confirmed).** The question asks to "show net contribution per dollar ... for
  each bookable winner". The agent row ranks by that figure but never states it. The gold
  rationale gives $5.39 versus $4.70. case_34 has the same gap (clicks per 100 playbacks), which
  EV-T06 already flags.
- **Creative claims about viewer loss** (case_05, 12, 25, 26, 30) scored 3 because the judge
  packet has no video-segment detail to check them against. This may be a gap in the packet, not
  in the agent. Check the traces before changing the prompt.
- Single cases: case_01 calls a fundable-but-not-funded pair "ineligible"; case_02 does not name
  the ad and scope of the delivery it rejects; case_15 uses an "Android" label the records do not
  support.

## Round 4 — 2026-12-13: requested figures in the rationale; judge test cost and timing

**Test cost and timing were a judge error, not an agent gap.** Only case_636 and case_637 give
test prices, and no tuning request gives a result-needed-by date. The judge had marked tests down
for missing cost or timing anyway, reading the brief's decision deadline ("within three days of
the reporting cutoff") as a test deadline. EV-R09 makes feasibility fields without prices a FAIL,
so the agent could not have satisfied the judge without breaking the contract. Changes:
`judge_rubric.md` (test design) says cost counts only with test prices and timing only with a
result-needed-by date, and that the decision deadline is not a test deadline. The judge packet
now labels the brief's deadline `decision_deadline` (it was `deadline`). The evals.md rubric row
was updated to match.

**Per-dollar figure.** `agent_system.md` rationale rule: state each figure the question asks to
see, for each named pair, and where to read it (`rank_value`, `per_100_spend`, segment rates,
`estimate_test`). When no tool returns the figure, give counts ("13 of 14"), not a computed
percentage. Also: under 600 characters (EV-C10), but shorten by cutting restatement, never by
dropping an ask's answer or a qualifier like "eligible". `get_video_segments` now returns
`cta_clicks_per_100_playbacks` (clicks ÷ playbacks at start × 100), because case_34 asks for that
rate and the agent may not compute it. Test added; pytest 376 passed.

First attempt (4a), without the "never drop" and "counts" clauses: case_12 and case_34 fixed, but
the length cap dropped "eligible" in case_13 (judge faithfulness 1) and the hard-stop placement in
case_17 (completeness 1). The rate line also led the agent to compute 92.86% itself in case_18.
The second attempt (4b) fixed all three.

| Metric (25 tuning cases) | Round 3 | Round 4b |
| --- | --- | --- |
| Verdicts with judge | 17 PASS / 8 WARN | 22 PASS / 3 WARN / 0 FAIL |
| Judge WARNs | 1 | 0 |
| Mean judge score | 4.48 | 4.88 |
| test_design | 3.29 | 5.00 (15) |
| completeness | 4.76 | 4.92 |
| Pair F1 / exact amounts / evidence recall | 1.000 / 100% / 0.966 | 1.000 / 100% / 0.964 |
| Longest rationale | over 600 on 4 cases | 482 characters |

Remaining WARNs: case_01 EV-T06 (pending pair not named in the rationale, unchanged).
case_636/637 EV-R10 are evaluator false positives: $15 and $50 come from `estimate_test`
(`per_arm_affordable_usd`, `estimated_cost_usd`), which EV-R10 does not count as supported.
Spend: agent $0.67 + $0.64, judge 50 calls $0.34; $1.64 in total.

## Evaluator: EV-R10 and the meta-eval on OpenAI — 2026-12-13

**EV-R10.** The supported figures now include each proposed test's feasibility figures,
recomputed from the stated price the same way EV-R09 does it: cost, money available after the
rollout, per-arm affordability, room left, and shortfall against the cost or the per-arm minimum.
The row's own fields are not trusted, and a price the question does not state adds nothing. The
judge's quote check uses the same list. Three tests were added; pytest 379 passed. Tuning rows
(round 4b) re-scored: **24 PASS / 1 WARN / 0 FAIL**, with case_01 EV-T06 left. Two judge calls were
billed because the packet carries the WARN findings, which changed for case_636 and case_637.

**Meta-eval** (`main.py eval --meta --judge`, gpt-6.1-terra, 60 calls, $0.42): deterministic suite
PASS (all mutations and both seeded bugs), M23 3/3, gold FAIL 0, gold judge WARN 3 (case_02, 15,
22; limit 3), **stability 16/20 within 1 point: FAIL** (bar 18/20).

Diagnosis: a second fresh pass on the same 20 gold rows ($0.07) had 7 of 20 pairs more than one
point apart. The reasons show the judge seeing the same thing and scoring it 5 one time and 3 the
next. The rubric anchors only 5, 3 and 1, so whether one small gap counts decides between 5 and
3. Most of the drift is in faithfulness, completeness and objective_fit. The one test_design
flip (case_01) is about how the decision rule defines the outcome, not cost or timing, so the
round-4 rubric change is not the cause. The gold judge WARNs (case_02 completeness 1 one time,
3 the next) come from the same instability. Not fixed. Options: a 4 anchor for a minor gap that
changes nothing, judge effort medium, or the median of three calls.

**4 anchor (fix).** `judge_rubric.md` gives every criterion a 4: nothing wrong, but a detail
the records cannot confirm, an answer that is indirect, a reason implied rather than stated, or a
test rule that could be more precise. It also says to use 4, not 3, for a gap that changes neither
the decision nor whether an ask is answered. The WARN rule (any score of 2 or lower, or a mean
under 3.5) is unchanged, so a 4 cannot raise a WARN. The evals.md 5.2 table gained a 4 column.
Meta-eval rerun (60 calls, $0.38): **all bars met.** Stability 19/20 (was 16/20), gold judge WARN
0 (was 3), M23 still caught 3/3, deterministic suite PASS, gold FAIL 0. The tuning-row judge
scores in round 4b were made with the old rubric. They were re-judged afterwards (below).

**Tuning rows re-judged with the 4 anchor** (25 calls, $0.16): 24 PASS / 1 WARN / 0 FAIL (case_01
EV-T06), no judge WARN, mean 4.61 (4.88 under the old rubric). By criterion: faithfulness 4.08,
creative_reasoning 4.18 (17), test_design 4.93 (15), completeness 4.88, objective_fit 4.96.
Faithfulness is 4 on 23 of 25 cases, and every one of those reasons says a detail "cannot be
confirmed from the supplied records". The judge packet is the cause, not the agent. It looks up
only the first 24 `evidence_refs`, so a video segment cited only in a creative recommendation's
`source_id` is never shown. `recomputed_pairs` lines leave out the secondary numerator and
denominator ("1 of 14 reviewed", "33 checkouts"), and settle or report dates are not in the
packet. The judge used to split this between 3 and 5 at random; now it gives a steady 4, so
faithfulness says little about the agent until the packet carries those records.

**Judge packet records (fix).** The packet built `cited` from `evidence_refs` but never put it
in the payload. The rubric told the judge to check "the cited records", and it never received
any. `_cited` now collects sources from creatives and comparisons first, then `evidence_refs`,
each record once, up to 40, and the packet sends them as `cited_records`. Each `recomputed_pairs`
line adds the pair's deliveries, the secondary counts ("2 of 8"), the settle date of any pending
outcome or secondary report, and the latest funnel counts at the cutoff (for example
`test_drive_booked 36`). Market labels add audience, channel, device, OS and age band. The rubric
says where to look before calling something unconfirmed. Test added; pytest 380 passed. Packets
are about 17k characters.

| | 4-anchor only | + packet records |
| --- | --- | --- |
| Meta-eval | all bars met (stability 19/20, gold judge WARN 0, M23 3/3) | all bars met (same) |
| Tuning verdicts | 24 PASS / 1 WARN | 24 PASS / 1 WARN |
| Mean judge score | 4.61 | 4.79 |
| faithfulness | 4.08 (23 of 25 at 4) | 4.56 (11 at 4) |
| creative_reasoning | 4.18 | 4.53 |

Remaining 4s: visual scene descriptions the judge cannot see (case_05, 10, 12, 16, 17, 25, 28, 33;
it gets no media reading), caps implied rather than named (case_01, 15, 24 objective_fit), and
case_636 leaving the $10 room implicit. case_13: the judge cannot confirm the January 22 deadline
because the packet does not include `as_of`, and the brief's deadline is relative to the cutoff.
Spend: meta-eval 60 calls $0.47, tuning re-judge 25 calls $0.20.

## Round 5 — 2026-12-13: the remaining judge 4s, by cause (partly verified: OpenAI credits ran out)

The 4s on the tuning rows after the packet-records fix, sorted by cause:

| Cause | Cases | Agent problem? | Change |
| --- | --- | --- | --- |
| Visual descriptions the judge cannot see | 05, 10, 12, 16, 17, 25, 28, 33 (faithfulness and creative) | No. Every claim matches the agent's inspect_media reading, and two were checked against the media by eye: case_16's 00:03.47 frame shows the reindeer holding the can; case_17's ad_73 image reads "VIDYA NAGAR, NANDKHEDA ROAD, PARBHANI, MAHARASHTRA -431401", word for word as quoted | Judge sees the media: new `evaluation/media.py` (own decoding, no `agent` import) attaches the image or carousel card, or for a video the opening frame plus the start, middle and end of the referenced range; at most 4 per ad and 8 per case; 768 px JPEG, cached in `.cache/judge_media`. Sent as image parts with detail high on the OpenAI transport; other providers get `media_frames: "not supported"`. Image digests are part of the judge cache key. Rubric: check visual claims against the images |
| A/B test design not in the packet | 32 (faithfulness: "randomized", control and treatment labels) | Unknown until judged | `cited_records` now starts with each named comparison's arm rows (assignment method, changed element, held fixed) |
| Deadline relative to the cutoff | 13 | No | Packet has `as_of` and the request's `decision_deadline` |
| Cap implied, not named | 01, 15, 24 (objective_fit) | Yes, minor | agent_system.md: when a cap binds, name it with its amount |
| Room above the test implicit | 636 (completeness) | Yes, but the agent could not quote it: no tool returned the figure | `estimate_test` returns `room_after_test_usd` (available minus cost); prompt and tool description mention it. EV-R10 already accepts it |
| Loose wording | 29 | Yes, minor | None; a real 4 |

Tests: pytest 382 passed (media frames, packet fields, `room_after_test_usd`). The
no-hardcoding test caught a dataset ID in a media.py comment; fixed.

**Run stopped: the OpenAI account has no credits left.** Round-5 run 20261213T072218Z-c3b80d
finished case_34 and case_01 ($0.04), then case_02, 05 and 06 failed with HTTP 429 "You have no
credits remaining" and the run stopped. Those three traces were left without a final row, so they
were restored from the round-4b backup. The tuning traces are now round 5 for case_01 and
case_34 and round 4b for the other 23. case_01 now names both caps with amounts ("the Seattle
scope cap is $110 and Boston text's ad limit is $55") and the pending Seattle text pair, which
clears its EV-T06 WARN. Deterministic checks on the 25 current rows: **25 PASS**. Calibration:
pair F1 1.000, exact amounts 100%, evidence recall 0.961.

**Completed after credits were added.** The run resumed (20261213T072718Z-d7c131: 23 written,
0 failed, $0.53). All 25 tuning cases now use the round-5 prompt. validate PASS (25 rows, 0
failures, 0 warnings); calibration pair F1 1.000, exact amounts 100%, evidence recall 0.965. A
live probe on gold case_34 confirmed the image transport: 4 frames sent as image parts, 4,170
input tokens, and the judge cites the "attached frames".

| Metric | Round 4b, packet records only | Round 5 (media, A/B design, as_of, agent fixes) |
| --- | --- | --- |
| Meta-eval | all bars met, stability 19/20 | all bars met, stability 18/20 (bar 18), gold judge WARN 0, M23 3/3 |
| Tuning verdicts with judge | 24 PASS / 1 WARN | **25 PASS / 0 WARN / 0 FAIL** |
| Mean judge score | 4.79 | 4.92 |
| faithfulness / creative_reasoning | 4.56 / 4.53 | 4.88 / 4.81 |
| completeness / objective_fit | 4.96 / 4.88 | 4.88 / 5.00 |

Remaining 4s: case_10, 12 and 16 make a visual claim about a scene the attached frames do not
show. The claim is usually about a later scene to move into the opening, but the frames come
from the referenced range, which is the opening. That is frame selection, not an agent error.
case_18 completeness (wants percentages, but the agent correctly gives counts because no tool
returns an attendance rate), case_22 (an eligibility point stated indirectly), case_637 (the
counting definition is implicit). Spend: agent $0.53, probe $0.01, meta-eval 60 calls $0.43,
re-judge 25 calls $0.20.

**Later-scene frames.** `evaluation/media.py` adds video frames at 50% and 85% of the video when
they fall outside the referenced range (MAX_PER_AD 6; the per-case cap stays 8). The frames were
checked by eye: case_12's 00:15 frame shows the furnished room with the animal figures. The
media test now also checks for a frame after the referenced range; pytest 382 passed.
Meta-eval: all bars met, with stability 18/20, gold judge WARN 2 (limit 3), M23 3/3 and
deterministic PASS (25 calls billed, $0.12). The gold WARNs are not about frames. case_09's question asks to "pull the
actual copy", and the gold rationale does not quote it, so the judge gave completeness 1. The other gold WARN
was overwritten in the cache by its fresh stability repeat, which raised none, so it is noise. Tuning re-judge (9 cases with
video creatives billed, $0.09): **25 PASS / 0 WARN**, case_10, 12 and 16 now 5 everywhere; mean 4.97
(completeness 4.88, everything else 5.00).

With the tuning set this close to the ceiling, the judge separates little. It still
catches the planted contradiction (M23 3/3) and the case_09 gold gap, so it is not simply
lenient. The real test is the held-out split.

## Freeze and held-out run — 2026-12-13

**Freeze.** `prompts/VERSION` and every prompt header went from 1 to 2. Only the header line
changed; `load_prompt` strips it, so the bodies and cached calls are unchanged.
`tests/test_llm.py` now pins version 2; pytest 382 passed. File hashes (sha256, first 16 hex
digits): agent_system.md 852dff3f4b1d39b6, understand.md df5f95ad3dcddf02, inspect_media.md
87ab6fffc936cdd2, ab_text.md cb18693fc9ec983c, judge_rubric.md d5144d84973ef51a. The code is
frozen with the prompts: tool descriptions, `estimate_test` and `get_video_segments` fields. The
run manifest records prompt version 2.

**Held-out run.** Run 20261213T080612Z-1cd521 on the 12 held-out cases (case_03, 04, 08, 11, 14,
19, 20, 21, 23, 27, 31, 35): 12 accepted in 3–5 turns, 0 failed, $0.32. Traces from earlier
sessions for those cases were copied to the scratchpad unopened before the run. Report:
`evaluation/calibration_held_out.md`. The judge (12 calls, $0.10) report is in the scratchpad.

| Target (held-out) | Result | Target |
| --- | --- | --- |
| Rows passing validate | 100% (12/12, 0 warnings) | 100% |
| Deterministic FAIL | 0 | 0 |
| Allocation pair F1 | 1.000 | ≥ 0.85 |
| Amount MAE / exact amounts | $0.00 / 100% | reported |
| Unallocated within $5 | 100% | ≥ 85% |
| Metric value agreement | 100% | ≥ 95% |
| Status agreement / metric coverage | 100% / 1.000 | ≥ 95% / ≥ 0.95 |
| Evidence ID recall / precision | 0.948 / 0.907 | ≥ 0.7 / reported |
| Mean judge score | 4.80 (40 scores) | ≥ 4.0 |

**M3 targets met.** Verdicts with the judge: 9 PASS / 3 WARN / 0 FAIL. Each disagreement read by
hand (evals.md 8.3). Gold and agent fund the same pairs with the same amounts in all 12, so the
disagreements are only the WARNs and evidence citations:

| Case | Flag | Reading | Label |
| --- | --- | --- | --- |
| case_19 | judge faithfulness 1, creative_reasoning 1: "the phone shot follows" the opening, but the phone shows in the 00:02.668 frame | Checked by eye: 0–2.6 s is a person at a door, and the phone shot starts at the cut on the segment boundary (00:02.669). The claim is right. The "end of range" frame in `evaluation/media.py` is taken 1 ms before the boundary, on the next shot | **evaluator error** (frame picker) |
| case_20 | EV-R10: 54.05 not supported | 20 of 37 starts became qualifying orders: the `step_rate_pct` the calculator returned. EV-R10 does not count funnel step rates | **evaluator error** (EV-R10) |
| case_27 | EV-R10: 578 and 494 not supported | The question asks for net contribution after reversing one credited order; these are the calculator's net values at one outcome less ($620 − $42, $536 − $42). EV-R10 does not count one-outcome sensitivity for net value | **evaluator error** (EV-R10) |
| case_35 | evidence recall 0.75 | Does not cite ad_75 and ad_76 records or ad_75's delivery; same plan and reasoning as gold | acceptable alternative |

No agent error was found on the held-out set, so no prompt change follows.

**Evaluator fixes (prompts untouched).**
- `evaluation/media.py`: the range-end frame now sits inside the range (end minus a fifth of the
  range, at most 300 ms), because a range usually ends on a cut.
- EV-R10 (`supported_numbers`): accepts net value at one credited outcome more or less (and per
  dollar), and `funnel_rates`: percent rates between any two reported event counts of a pair,
  recomputed from the latest outcome snapshots at the cutoff (20 values for case_20). An invented
  53.17% (case_20) and $571 (case_27) are still flagged. A plain 53.00 already matched an existing
  dollar figure, because EV-R10 compares numbers without units.
- Tests: EV-R10 on the held-out wording, and the range-end frame (00:07.500 for a range ending at
  00:07.8). `tests/test_no_hardcoding.py` treats `calibration_held_out.md` as generated. pytest
  383 passed.

Meta-eval: all bars met. Stability 18/20, gold judge WARN 1 (limit 3), M23 3/3, deterministic
PASS, gold FAIL 0. 25 calls billed, $0.19. Held-out re-judged (3 billed, $0.03): **12 PASS / 0
WARN / 0 FAIL**, mean judge 4.95 (faithfulness 4.92, creative_reasoning 4.50 over 2,
test_design 5.00, completeness 5.00, objective_fit 5.00). case_19 is now 4/4 rather than 1/1: the
frames neither show nor rule out the brief phone shot after the opening. A frame just after the
range end would let the judge check "follows" claims; not done.

## Evaluator changes made alongside (not prompt tuning)

- `recompute`: a net_value pair with settled outcomes but no value per outcome is `unavailable`,
  as the agent reports it (SYN-05 found the disagreement; the old status would have raised a
  false EV-R status mismatch).
- Judge verdicts, following evals.md 5.2–5.4: a quote counts only for its own criterion; test_design and
  creative_reasoning are N/A when neither the row nor the request has one; a faithfulness low
  score whose quoted figures all match the recomputation is dropped; the score schema allows
  null. On the 25 tuning gold rows, re-scored from the judge cache, WARN went from 12 to 8. What remains is
  the free judge misreading dense tables (e.g. it read case_07's ad_28/scope_48 as 17.65% when
  it is 7.14%).

## Next

- Judge stability has been exactly at the 18/20 bar twice. If it drops, try judge effort medium
  or the median of three calls.
- Optional: a judge frame just after the referenced range, for claims about what follows it
  (case_19 4/4).
- P9: the full scored run on prompt version 2.
- case_01 EV-T06 (pending pair not named in the rationale).
