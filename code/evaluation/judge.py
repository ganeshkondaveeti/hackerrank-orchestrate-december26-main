"""LLM judge (evals.md section 5). One structured call per case. It cannot create or clear a FAIL."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from evaluation.catalog import Catalog, Request
from evaluation.checks.recompute import Candidate
from evaluation.findings import Finding
from evaluation.checks.reasoning import supported_numbers
from evaluation.numbers import claim_numbers, close, r2
from evaluation.rows import OutputRow
from evaluation.runtime import CODE_DIR, judge_role, provider


RUBRIC_PATH = CODE_DIR / "agent" / "llm" / "prompts" / "judge_rubric.md"
CRITERIA = ("faithfulness", "creative_reasoning", "test_design", "completeness", "objective_fit")
def _score_field() -> dict:
    return {
        "type": "object",
        "properties": {
            "score": {"type": ["integer", "null"]},  # null: the criterion does not apply (evals.md 5.2)
            "reason": {"type": "string"},
        },
        "required": ["score", "reason"],
    }


_SCHEMA = {
    "type": "object",
    "properties": {
        "case_id": {"type": "string"},
        "scores": {
            "type": "object",
            "properties": {name: _score_field() for name in CRITERIA},
            "required": list(CRITERIA),
        },
        "dominance_gaps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "pair": {"type": "string"},
                    "reason_given": {"type": "boolean"},
                    "assessment": {"type": "string"},
                },
                "required": ["pair", "reason_given", "assessment"],
            },
        },
        "issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "field": {"type": "string"},
                    "quote": {"type": "string"},
                    "problem": {"type": "string"},
                },
                "required": ["field", "quote", "problem"],
            },
        },
        "overall_note": {"type": "string"},
    },
    "required": ["case_id", "scores", "dominance_gaps", "issues", "overall_note"],
}


class JudgeError(RuntimeError):
    pass


class Judge:
    def __init__(self, *, run_id: str | None = None, complete=None, usage_path: Path | None = None) -> None:
        self.run_id = run_id or "judge"
        self.model, self.effort, self.max_tokens = judge_role()
        self.provider = provider()
        self._complete = complete
        self.usage_path = usage_path if usage_path is not None else CODE_DIR / "traces" / "usage.jsonl"
        self.cache_dir = CODE_DIR / ".cache" / "judge"
        self._last_call = 0.0
        self.system = _rubric()

    def judge_case(
        self,
        catalog: Catalog,
        request: Request,
        row: OutputRow,
        table: list[Candidate],
        findings: list[Finding],
        baseline: dict,
        trace: dict | None,
        gaps: list[str],
        *,
        fresh: bool = False,
    ) -> dict:
        packet = _packet(catalog, request, row, table, findings, baseline, trace, gaps)
        images = []
        if self.provider in IMAGE_PROVIDERS and self._complete is None:
            from evaluation.media import judge_images
            images = judge_images(catalog, row)
        packet["media_frames"] = [image.caption for image in images] if images else (
            "none attached" if self.provider in IMAGE_PROVIDERS else f"not supported for {self.provider}")
        raw = self._call(json.dumps(packet, ensure_ascii=False, default=str), images=images, fresh=fresh)
        parsed = _parse(raw)
        return _verdict(
            parsed, gaps, _row_text(row),
            supported=supported_numbers(catalog, request, row, table, trace),
            test_applies=_test_applies(request, row),
            creative_applies=_creative_applies(request, row),
        )

    def _call(self, user: str, *, images=(), fresh: bool = False) -> str:
        if self._complete is not None:
            return self._complete(self.system, user)
        digests = "".join(f"\n{image.digest}" for image in images)
        key = hashlib.sha256(
            f"{self.provider}\n{self.model}\n{json.dumps(_SCHEMA, sort_keys=True)}\n{self.system}\n{user}{digests}".encode()
        ).hexdigest()
        cached = self.cache_dir / f"{key}.json"
        if cached.is_file() and not fresh:
            payload = json.loads(cached.read_text(encoding="utf-8"))
            self._record(payload.get("usage") or {}, cache_hit=True)
            return payload["text"]
        self._pace()
        text, usage = _http(self.provider, self.model, self.max_tokens, self.system, user, images)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps({"text": text, "usage": usage}, ensure_ascii=False), encoding="utf-8")
        self._record(usage, cache_hit=False)
        return text

    def _pace(self) -> None:
        # The free Gemini minute is about 10 requests. Stay under it.
        gap = 6.5 if self.provider == "gemini" else 0.0
        wait = gap - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()

    def _record(self, usage: dict, *, cache_hit: bool) -> None:
        record = {
            "role": "judge",
            "model": self.model,
            "case_id": None,
            "input_tokens": int(usage.get("input_tokens") or 0),
            "output_tokens": int(usage.get("output_tokens") or 0),
            "cache_creation_input_tokens": int(usage.get("cache_creation_input_tokens") or 0),
            "cache_read_input_tokens": int(usage.get("cache_read_input_tokens") or 0),
            "batch": False,
            "cache_hit": cache_hit,
            "latency_ms": 0,
            "stop_reason": "end_turn",
            "prompt_hash": "",
            "run_id": self.run_id,
        }
        self.usage_path.parent.mkdir(parents=True, exist_ok=True)
        with self.usage_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(record, separators=(",", ":")) + "\n")


def _rubric() -> str:
    text = RUBRIC_PATH.read_text(encoding="utf-8")
    header, _, body = text.partition("\n")
    if not header.startswith("version:"):
        raise JudgeError("judge rubric is missing its version header")
    return body.strip()


def _packet(catalog, request, row, table, findings, baseline, trace, gaps) -> dict:
    facts = (trace or {}).get("facts") or {}
    brief = catalog.briefs.get(request.campaign_id)
    cited = _cited(catalog, row)
    tools = []
    if trace:
        for event in trace.get("events") or []:
            for call in event.get("tool_calls") or []:
                tools.append(call.get("name"))
    return {
        "case_id": request.case_id,
        "question": request.question,
        "objective": request.objective,
        "as_of": request.as_of,
        "decision_deadline": request.decision_deadline,
        "budget_usd": request.budget_usd,
        "secondary": {
            "metric": request.secondary_metric,
            "operator": request.secondary_operator,
            "limit": request.secondary_limit_pct,
        },
        "asks": facts.get("asks") or [],
        "brief": None if brief is None else {
            "goal": brief.about[:500],
            "qualifying_outcome": brief.qualifying_outcome,
            "budget_usd": brief.total_budget_usd,
            "decision_deadline": brief.decision_deadline_text,
        },
        "row": {
            "allocations": row.allocations,
            "unallocated_budget_usd": row.unallocated,
            "metrics": row.metrics,
            "creatives": row.creatives,
            "comparisons": row.comparisons,
            "rationale": row.rationale,
        },
        "plan_lines": _plan_lines(row),
        "recomputed_pairs": _pair_lines(request, row, table, _markets(catalog, request), _pair_extras(catalog, request, table)),
        "cited_records": cited,
        "findings": [finding.line() for finding in findings if finding.severity in {"FAIL", "WARN"}],
        "baseline": baseline,
        "dominance_gaps": gaps,
        "trace": {"tools": tools[:40]},
    }


MAX_CITED = 40
IMAGE_PROVIDERS = {"openai"}  # judge transports that attach media_frames images


def _cited(catalog: Catalog, row) -> list[dict]:
    """The records behind the row's claims: sources named in creatives and comparisons first (a
    video segment is often cited only there), then evidence_refs. Each record once."""
    wanted: list[tuple[object, object]] = []
    for item in row.creatives:
        wanted.append((item.get("source_id"), item.get("reference")))
    for comp in row.comparisons:
        wanted.append((comp.get("source_id"), None))
    for item in row.evidence:
        wanted.append((item.get("source_id"), item.get("detail")))
    out: list[dict] = []
    seen: set[str] = set()
    for comp in row.comparisons:
        comparison_id = comp.get("comparison_id")
        if isinstance(comparison_id, str) and comparison_id not in seen:
            arms = [dict(arm) for arm in catalog.comparison_arms(comparison_id)]
            if arms:
                seen.add(comparison_id)
                out.append({"source_id": comparison_id, "detail": "A/B test design, one line per arm delivery",
                            "record": {"arms": arms}})
    for source_id, detail in wanted:
        if not isinstance(source_id, str) or source_id in seen:
            continue
        record = _record(catalog, source_id)
        if record is None:
            continue
        seen.add(source_id)
        out.append({"source_id": source_id, "detail": detail, "record": record})
        if len(out) >= MAX_CITED:
            break
    return out


def _pair_extras(catalog: Catalog, request: Request, table: list[Candidate]) -> dict[tuple[str, str], str]:
    """Per pair: delivery IDs, the secondary counts, settle dates of pending reports and the latest
    funnel counts at the cutoff, so counts and dates a rationale quotes can be checked."""
    funnel: dict[str, dict[str, int]] = {}
    for snap in catalog.latest_outcomes(request.as_of):
        if snap.get("stage") == "funnel" and snap.get("count") is not None:
            funnel.setdefault(snap["delivery_id"], {})[snap["event"]] = int(snap["count"])
    extras = {}
    for c in table:
        parts = [f"deliveries {', '.join(c.delivery_ids)}"]
        if c.numerator is not None and c.denominator is not None:
            parts.append(f"secondary counts {c.numerator} of {c.denominator}")
        settles = []
        for report_id in c.outcome_report_ids:
            snap = catalog.outcome(report_id) or {}
            if snap.get("settles_on"):
                settles.append(f"outcome {report_id} settles {snap['settles_on']}")
        for report_id in c.secondary_report_ids:
            snap = catalog.secondary(report_id) or {}
            if snap.get("settles_on"):
                settles.append(f"secondary {report_id} settles {snap['settles_on']}")
        parts += settles
        totals: dict[str, int] = {}
        for delivery_id in c.delivery_ids:
            for event, count in funnel.get(delivery_id, {}).items():
                totals[event] = totals.get(event, 0) + count
        if totals:
            parts.append("funnel " + ", ".join(f"{event} {count}" for event, count in sorted(totals.items())))
        extras[c.pair] = "; ".join(parts)
    return extras


def _record(catalog: Catalog, source_id: object) -> dict | None:
    if not isinstance(source_id, str):
        return None
    for lookup in (catalog.outcome, catalog.secondary, catalog.limit, catalog.delivery, catalog.segment, catalog.ad):
        row = lookup(source_id)
        if row:
            return {key: value for key, value in row.items() if key != "media_path"}
    return None


def _parse(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise JudgeError("judge returned non-JSON") from exc
    if not isinstance(payload, dict):
        raise JudgeError("judge returned a non-object")
    return payload


def _verdict(
    payload: dict,
    gaps: list[str],
    row_text: str | None = None,
    *,
    supported: list[float] | None = None,
    test_applies: bool = True,
    creative_applies: bool = True,
) -> dict:
    scores = payload.get("scores") or {}
    issues = payload.get("issues") or []
    applicable = []
    errors = []
    for name in CRITERIA:
        entry = scores.get(name) or {}
        score = entry.get("score") if isinstance(entry, dict) else None
        reason = str(entry.get("reason") or "") if isinstance(entry, dict) else ""
        if score is None:
            continue
        try:
            score = int(score)
        except (TypeError, ValueError):
            errors.append(f"{name} score is not an integer")
            continue
        if name == "test_design" and not test_applies:
            errors.append("test_design does not apply: no test was asked for, cited or proposed")
            entry["score"] = None
            continue
        if name == "creative_reasoning" and not creative_applies:
            errors.append("creative_reasoning does not apply: no creative ask or recommendation")
            entry["score"] = None
            continue
        if score <= 2:
            # An issue quote is a claim in the row, so it can stand only for faithfulness.
            quotes = _quotes(reason, issues if name == "faithfulness" else [], row_text)
            if not quotes:
                errors.append(f"{name} scored {score} without a quote found in the row and was not counted")
                entry["score"] = None
                continue
            if name == "faithfulness" and supported is not None and all(_figures_hold(q, supported) for q in quotes):
                errors.append(f"{name} scored {score}, but the recomputation supports every figure quoted; not counted")
                entry["score"] = None
                continue
        applicable.append(score)
    raises = False
    if any(score <= 2 for score in applicable):
        raises = True
    if applicable and sum(applicable) / len(applicable) < 3.5:
        raises = True
    for gap in payload.get("dominance_gaps") or []:
        if isinstance(gap, dict) and gap.get("reason_given") is False:
            raises = True
    if gaps and not payload.get("dominance_gaps"):
        # The judge was shown gaps and did not accept them. Count that as unexplained
        # only when it also marked no reason. Silence is not a WARN by itself.
        pass
    return {
        "case_id": payload.get("case_id"),
        "scores": scores,
        "dominance_gaps": payload.get("dominance_gaps") or [],
        "issues": payload.get("issues") or [],
        "overall_note": payload.get("overall_note") or "",
        "raises_warn": raises,
        "judge_errors": errors,
        "mean": None if not applicable else round(sum(applicable) / len(applicable), 2),
    }


_QUOTE_RE = re.compile(r'"([^"]{6,})"|\u201c([^\u201d]{6,})\u201d|(?:^|\s)\'([^\']{6,})\'')


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9%$.]+", " ", text.lower()).split())


def _quoted(reason: str, issues: list, row_text: str | None = None) -> bool:
    return bool(_quotes(reason, issues, row_text))


def _quotes(reason: str, issues: list, row_text: str | None = None) -> list[str]:
    """The quotes a low score stands on. With the row text, a quote must appear in it word for
    word (punctuation and case aside); a quote the row does not contain is a misreading."""
    quotes = [next(g for g in m.groups() if g) for m in _QUOTE_RE.finditer(reason or "")]
    quotes += [str(i["quote"]) for i in issues if isinstance(i, dict) and i.get("quote")]
    if row_text is None:
        return quotes
    haystack = _norm(row_text)
    return [q for q in quotes if len(_norm(q)) >= 6 and _norm(q) in haystack]


def _figures_hold(quote: str, supported: list[float]) -> bool:
    """True when the quote states figures and the recomputation supports each of them.
    A quote with no figures is a wording claim, which stays with the judge."""
    numbers = claim_numbers(quote)
    return bool(numbers) and all(any(close(n, s) for s in supported) for n in numbers)


_TEST_WORDS = re.compile(r"\b(test|tests|tested|testing|experiment|a/b|split|holdout|arm|arms)\b", re.I)


_CREATIVE_WORDS = re.compile(
    r"\b(creative|creatives|copy|headline|wording|image|images|video|videos|frame|visual|carousel|"
    r"card|scene|opening|end card|cta|call to action|caption|story|stories|message|language)\b", re.I)


def _creative_applies(request: Request, row: OutputRow) -> bool:
    """creative_reasoning is N/A with no creative recommendation and no creative ask (evals.md 5.2)."""
    return bool(row.creatives) or bool(_CREATIVE_WORDS.search(request.question or ""))


def _test_applies(request: Request, row: OutputRow) -> bool:
    """test_design scores a test the client asked about, cited or that the plan proposes."""
    return bool(row.comparisons) or bool(_TEST_WORDS.search(request.question or ""))


def _row_text(row: OutputRow) -> str:
    return json.dumps([row.allocations, row.unallocated, row.metrics, row.creatives, row.comparisons,
                       row.evidence, row.rationale], ensure_ascii=False, default=str)


def _plan_lines(row: OutputRow) -> list[str]:
    lines = [f"{a.get('ad_variant_id')} in {(a.get('scope') or {}).get('scope_id')}: ${a.get('allocation_usd')}"
             for a in row.allocations]
    lines.append(f"unallocated: ${row.unallocated}")
    return lines


def _derived_text(c: Candidate) -> str:
    """Figures a plan often quotes, so the judge reads them instead of computing them."""
    parts = []
    if c.spend_usd and c.qualifying_outcomes is not None:
        parts.append(f"outcomes per $100 {r2(c.qualifying_outcomes / c.spend_usd * 100)}")
    if c.net_value_usd is not None:
        parts.append(f"net value ${r2(c.net_value_usd)}")
    if c.net_per_dollar is not None:
        parts.append(f"net value per $ {r2(c.net_per_dollar)}")
    return ("; " + ", ".join(parts)) if parts else ""


def _markets(catalog: Catalog, request: Request) -> dict[str, str]:
    """A readable market for each client scope, so place names in the row can be matched."""
    out = {}
    for scope in catalog.scopes_for(request.case_id):
        keys = ("region", "country", "audience", "platform", "channel", "device", "os", "language", "age_band")
        parts = [scope.get(k) for k in keys if scope.get(k)]
        out[scope["scope_id"]] = ", ".join(str(p) for p in parts)
    return out


def _pair_lines(request: Request, row: OutputRow, table: list[Candidate],
                markets: dict[str, str] | None = None,
                extras: dict[tuple[str, str], str] | None = None) -> list[str]:
    """One plain line per delivered pair: the recomputed facts the judge checks the row against."""
    funded = {(a.get("ad_variant_id"), (a.get("scope") or {}).get("scope_id")): a.get("allocation_usd")
              for a in row.allocations}
    lines = []
    for c in table:
        if not c.campaign_ad:
            continue
        sec = (f"{c.secondary_status} {r2(c.secondary_value)}% "
               f"({'meets' if c.meets_limit else 'misses' if c.meets_limit is False else 'unknown vs'} "
               f"{request.secondary_operator} {request.secondary_limit_pct:g}%)")
        lines.append(
            f"{c.ad_id}/{c.scope_id} ({(markets or {}).get(c.scope_id, 'peer or other scope')}): "
            f"{'eligible' if c.eligible else 'ineligible scope'}; "
            f"primary {c.primary_status} {r2(c.primary_value)}; secondary {sec}; "
            f"spend ${r2(c.spend_usd)}, outcomes {c.qualifying_outcomes}{_derived_text(c)}; pair cap {c.pair_cap_usd}, "
            f"scope cap {c.scope_cap_usd}; fundable {'yes' if c.fundable else 'no'}; "
            f"funded {'$' + str(funded[c.pair]) if c.pair in funded else 'no'}"
            + (f"; {extras[c.pair]}" if extras and c.pair in extras else ""))
    return lines


def _http(provider_name: str, model: str, max_tokens: int, system: str, user: str, images=()) -> tuple[str, dict]:
    if provider_name == "openai":
        return _openai(model, max_tokens, system, user, images)
    if provider_name == "gemini":
        return _gemini(model, max_tokens, system, user)
    if provider_name == "groq":
        return _groq(model, max_tokens, system, user)
    if provider_name == "anthropic":
        return _anthropic(model, max_tokens, system, user)
    raise JudgeError(f"no judge transport for provider {provider_name}")


def _gemini(model: str, max_tokens: int, system: str, user: str) -> tuple[str, dict]:
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise JudgeError("GEMINI_API_KEY is not set")
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + urllib.request.quote(model, safe="") + ":generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": 0,
            "responseMimeType": "application/json",
            "responseJsonSchema": _SCHEMA,
        },
    }
    payload = _post(url, {"x-goog-api-key": key, "Content-Type": "application/json"}, body)
    usage_raw = payload.get("usageMetadata") or {}
    cached = int(usage_raw.get("cachedContentTokenCount") or 0)
    usage = {
        "input_tokens": max(0, int(usage_raw.get("promptTokenCount") or 0) - cached),
        "output_tokens": int(usage_raw.get("candidatesTokenCount") or 0) + int(usage_raw.get("thoughtsTokenCount") or 0),
        "cache_read_input_tokens": cached,
    }
    candidates = payload.get("candidates") or []
    if not candidates:
        raise JudgeError("judge response had no candidates")
    texts = [
        part.get("text", "")
        for part in (candidates[0].get("content") or {}).get("parts") or []
        if part.get("text") and not part.get("thought")
    ]
    if not texts:
        raise JudgeError("judge response had no text")
    return "\n".join(texts), usage


def _groq(model: str, max_tokens: int, system: str, user: str) -> tuple[str, dict]:
    key = os.environ.get("GROQ_API_KEY", "")
    if not key:
        raise JudgeError("GROQ_API_KEY is not set")
    body = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": {"type": "json_object"},
    }
    payload = _post(
        "https://api.groq.com/openai/v1/chat/completions",
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        body,
    )
    usage_raw = payload.get("usage") or {}
    text = ((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    return text, {
        "input_tokens": int(usage_raw.get("prompt_tokens") or 0),
        "output_tokens": int(usage_raw.get("completion_tokens") or 0),
    }


def _openai_content(user: str, images) -> str | list[dict]:
    """Text alone, or the text followed by each image with its caption (Chat Completions parts)."""
    if not images:
        return user
    import base64

    parts: list[dict] = [{"type": "text", "text": user}]
    for image in images:
        parts.append({"type": "text", "text": f"media_frames: {image.caption}"})
        data = base64.b64encode(image.jpeg).decode("ascii")
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}", "detail": "high"}})
    return parts


def _openai(model: str, max_tokens: int, system: str, user: str, images=()) -> tuple[str, dict]:
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key:
        raise JudgeError("OPENAI_API_KEY is not set")
    body = {
        "model": model,
        # Covers reasoning tokens too; reasoning models take no temperature.
        "max_completion_tokens": max_tokens,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": _openai_content(user, images)}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "verdict", "strict": False, "schema": _SCHEMA}},
    }
    payload = _post(
        "https://api.openai.com/v1/chat/completions",
        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        body,
    )
    usage_raw = payload.get("usage") or {}
    cached = int((usage_raw.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    choice = (payload.get("choices") or [{}])[0]
    text = (choice.get("message") or {}).get("content") or ""
    if not text:
        raise JudgeError(f"judge response had no text (finish_reason {choice.get('finish_reason')})")
    return text, {
        "input_tokens": max(0, int(usage_raw.get("prompt_tokens") or 0) - cached),
        "output_tokens": int(usage_raw.get("completion_tokens") or 0),
        "cache_read_input_tokens": cached,
    }


def _anthropic(model: str, max_tokens: int, system: str, user: str) -> tuple[str, dict]:
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        raise JudgeError("ANTHROPIC_API_KEY is not set")
    import anthropic

    client = anthropic.Anthropic(api_key=key)
    message = client.messages.create(
        model=model, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(block.text for block in message.content if getattr(block, "type", None) == "text")
    usage = message.usage
    return text, {
        "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
        "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
        "cache_creation_input_tokens": int(getattr(usage, "cache_creation_input_tokens", 0) or 0),
        "cache_read_input_tokens": int(getattr(usage, "cache_read_input_tokens", 0) or 0),
    }


def _post(url: str, headers: dict[str, str], body: dict) -> dict:
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers={"User-Agent": "campaign-allocation-agent/1.0", **headers}, method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise JudgeError(f"judge HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise JudgeError("judge connection failed") from exc
    if not isinstance(payload, dict):
        raise JudgeError("judge returned an unexpected body")
    return payload
