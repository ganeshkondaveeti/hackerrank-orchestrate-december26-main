"""The manual tool loop (architecture §6C, implementation-plan P5).

Each turn sends the history to ``LLM.step``, runs every tool call in the reply, and returns
all results in one user message. ``submit_plan`` is reviewed (``agent.reconcile.review``):
an accepted plan ends the loop; a rejected one gets the errors back as that call's result,
for at most ``correction_rounds`` rounds, after which the last-resort cut applies. After
``max_turns`` turns the loop sends one final request to submit. Every turn, tool call and
review goes into the case trace.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Literal, Sequence

from agent.context import CaseContext
from agent.io.trace import CaseTrace
from agent.llm.client import LLM
from agent.models import Plan
from agent.reconcile import Review, last_resort_cut, review
from agent.tools.plan_tools import PlanInputError, parse_plan
from agent.tools.registry import dispatch, tool_definitions

NUDGE_NO_TOOL = ("Continue the investigation with the tools, then call submit_plan with the full plan. "
                 "Reply with tool calls, not prose.")
NUDGE_FINAL = ("Turn limit reached. Call submit_plan now with your best plan that passes check_plan: "
               "fund only pairs whose primary is confirmed and whose secondary is confirmed and meets the limit.")


# Tool errors that mean a reader was unavailable; the case goes on and the trace says so.
_DEGRADED = frozenset({"vision_unavailable", "inspection_budget", "media_unreadable", "too_many_images"})


@dataclass
class LoopResult:
    status: Literal["accepted", "cut", "no_plan"]
    plan: Plan | None
    turns: int
    correction_rounds: int
    warnings: list[str] = field(default_factory=list)
    cut_notes: list[str] = field(default_factory=list)


def _dump(result: dict[str, Any]) -> str:
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _append_user_text(history: list[dict[str, Any]], text: str) -> None:
    """Add text to the last user turn, or start one. Keeps roles alternating."""
    if history and history[-1]["role"] == "user":
        history[-1]["content"] = [*history[-1]["content"], {"type": "text", "text": text}]
    else:
        history.append({"role": "user", "content": [{"type": "text", "text": text}]})


async def run_loop(
    llm: LLM,
    ctx: CaseContext,
    *,
    system: str,
    messages: Sequence[dict[str, Any]],
    trace: CaseTrace,
    max_turns: int,
    correction_rounds: int,
) -> LoopResult:
    tools = tool_definitions()
    history: list[dict[str, Any]] = [dict(m) for m in messages]
    case_id = ctx.request.case_id
    rounds = 0
    last_review: Review | None = None
    last_checked: Plan | None = None
    accepted: Review | None = None
    exhausted = False
    turn = 0

    while turn < max_turns + 1 and accepted is None and not exhausted:
        turn += 1
        if turn == max_turns + 1:
            _append_user_text(history, NUDGE_FINAL)
            trace.add_event("final_request", turn=turn)
        message, record = await llm.step("agent", system, history, tools, case_id=case_id, campaign_index=0)
        history.append({"role": "assistant",
                        "content": [b.model_dump(mode="json", exclude_none=True) for b in message.content]})
        uses = [b for b in message.content if getattr(b, "type", None) == "tool_use"]
        text = " ".join(b.text for b in message.content if getattr(b, "type", None) == "text" and b.text).strip()
        trace.add_event("turn", turn=turn, model=record.model, stop_reason=message.stop_reason,
                        text=text[:2000] or None,
                        tool_calls=[{"id": u.id, "name": u.name, "input": u.input} for u in uses])
        if not uses:
            _append_user_text(history, NUDGE_NO_TOOL)
            continue

        results: list[dict[str, Any]] = []
        for use in uses:
            if use.name != "submit_plan":
                result, is_error = await dispatch(ctx, use.name, use.input)
                code = result["error"].get("code") if isinstance(result.get("error"), dict) else None
                if code in _DEGRADED:
                    trace.flag(f"{use.name}:{code}")
                if use.name == "check_plan" and not is_error:
                    last_checked = parse_plan((use.input or {}).get("plan"))
                trace.add_event("tool_result", turn=turn, id=use.id, name=use.name, is_error=is_error, result=result)
                results.append({"type": "tool_result", "tool_use_id": use.id, "content": _dump(result),
                                "is_error": is_error})
                continue
            try:
                plan = parse_plan((use.input or {}).get("plan"))
            except PlanInputError as exc:
                result, is_error = {"error": {"code": "bad_plan", "message": str(exc)}}, True
            else:
                last_review = review(plan, ctx)
                trace.add_event("review", turn=turn, ok=last_review.ok, errors=last_review.errors,
                                warnings=last_review.warnings, round=rounds)
                if last_review.ok:
                    accepted = last_review
                    result, is_error = {"status": "accepted"}, False
                elif rounds < correction_rounds:
                    rounds += 1
                    result = {**last_review.as_result(),
                              "instruction": f"Correction round {rounds} of {correction_rounds}: fix every "
                                             "error and call submit_plan again with the full plan."}
                    is_error = True
                else:
                    exhausted = True
                    result, is_error = {"status": "closed",
                                        "message": "correction rounds used up; the plan is cut to the limits"}, True
            trace.add_event("tool_result", turn=turn, id=use.id, name=use.name, is_error=is_error, result=result)
            results.append({"type": "tool_result", "tool_use_id": use.id, "content": _dump(result),
                            "is_error": is_error})
        history.append({"role": "user", "content": results})

    if accepted is None and last_review is None and last_checked is not None:
        # Turns ran out before a submission: the last plan the agent checked stands in for it.
        last_review = review(last_checked, ctx)
        trace.add_event("review", turn=turn, ok=last_review.ok, errors=last_review.errors,
                        warnings=last_review.warnings, round=rounds, source="last check_plan")
        trace.flag("checked_plan_used")
        if last_review.ok:
            accepted = last_review
    if accepted is not None:
        return LoopResult("accepted", accepted.plan, turn, rounds, warnings=accepted.warnings)
    if last_review is not None:
        cut, notes = last_resort_cut(last_review.plan, ctx)
        trace.add_event("cut", notes=notes)
        trace.flag("last_resort_cut")
        return LoopResult("cut", cut, turn, rounds, cut_notes=notes)
    trace.flag("no_plan_submitted")
    return LoopResult("no_plan", None, turn, rounds)
