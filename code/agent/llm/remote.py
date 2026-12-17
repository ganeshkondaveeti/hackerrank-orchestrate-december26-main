"""HTTP calls for Groq, Gemini and OpenAI. Anthropic stays on its SDK.

No extra package: the body is JSON over the standard library. The returned
dict is the same shape the Anthropic message cache already stores, so parse,
step and the response cache do not grow a second format.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

_OPEN = urllib.request.urlopen
_TIMEOUT = 120.0
_EFFORT = {"low": "low", "medium": "medium", "high": "high", "xhigh": "high", "max": "high"}
# Groq's edge rejects urllib's default "Python-urllib/x.y" agent with
# Cloudflare error 1010 (HTTP 403), so every request names the client.
_USER_AGENT = "campaign-allocation-agent/1.0"


class RemoteError(Exception):
    def __init__(self, kind: str, message: str) -> None:
        self.kind = kind
        self.message = message
        super().__init__(message)


def complete_http(
    provider: str,
    *,
    api_key: str,
    model: str,
    max_tokens: int,
    effort: str,
    system: list[dict[str, Any]],
    messages: list[dict[str, Any]],
    tools: list[Any] | None,
    schema: dict[str, Any] | None,
    schema_name: str,
) -> dict[str, Any]:
    if provider == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        body = _groq_body(model, max_tokens, effort, system, messages, tools, schema, schema_name)
        payload = post_json(url, headers, body)
        return _from_groq(payload, model)
    if provider == "openai":
        # The Responses API: Chat Completions refuses function tools together with reasoning
        # effort on current reasoning models (HTTP 400, checked live 2026-12-13).
        url = "https://api.openai.com/v1/responses"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        body = _openai_body(model, max_tokens, effort, system, messages, tools, schema, schema_name)
        payload = post_json(url, headers, body)
        # OpenAI answers with a dated snapshot ("gpt-6.1-terra-2026-..."); record the id that was
        # asked for, which is the one [pricing.models] and the ledger know.
        return _from_openai(payload, model)
    if provider == "gemini":
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.request.quote(model, safe='')}:generateContent"
        )
        headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
        body = _gemini_body(max_tokens, system, messages, tools, schema)
        payload = post_json(url, headers, body)
        return _from_gemini(payload, model)
    raise ValueError(f"no HTTP provider {provider!r}")


def post_json(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers={"User-Agent": _USER_AGENT, **headers}, method="POST",
    )
    try:
        with _OPEN(request, timeout=_TIMEOUT) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise RemoteError(_http_kind(exc.code), _error_text(exc.code, detail)) from exc
    except urllib.error.URLError as exc:
        raise RemoteError("connection", "connection to the model provider failed") from exc
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RemoteError("status", "model provider returned non-JSON") from exc
    if not isinstance(parsed, dict):
        raise RemoteError("status", "model provider returned an unexpected body")
    return parsed


def _http_kind(status: int) -> str:
    if status in (401, 403):
        return "credentials"
    if status == 429:
        return "rate_limit"
    return "status"


def _error_text(status: int, detail: str) -> str:
    message = ""
    try:
        parsed = json.loads(detail)
    except json.JSONDecodeError:
        parsed = None
    if isinstance(parsed, dict):
        error = parsed.get("error", parsed)
        if isinstance(error, dict):
            message = str(error.get("message") or error.get("status") or "")
        elif isinstance(error, str):
            message = error
    if not message:
        message = "model provider rejected the request"
    return f"{status} {message[:500]}"


def _system_text(system: list[dict[str, Any]]) -> str:
    return "\n".join(block.get("text", "") for block in system if block.get("text"))


def _groq_body(
    model: str,
    max_tokens: int,
    effort: str,
    system: list[dict[str, Any]],
    messages: list[dict[str, Any]],
    tools: list[Any] | None,
    schema: dict[str, Any] | None,
    schema_name: str,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": _system_text(system)}, *_openai_messages(messages)],
    }
    if model.startswith("openai/gpt-oss"):
        # Other Groq reasoning models take different values (Qwen: none/default).
        body["reasoning_effort"] = _EFFORT.get(effort, "medium")
    if tools:
        body["tools"] = [_openai_tool(tool) for tool in tools]
        body["tool_choice"] = "auto"
    elif schema is not None:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": schema_name, "strict": False, "schema": schema},
        }
    return body


def _openai_body(
    model: str,
    max_tokens: int,
    effort: str,
    system: list[dict[str, Any]],
    messages: list[dict[str, Any]],
    tools: list[Any] | None,
    schema: dict[str, Any] | None,
    schema_name: str,
) -> dict[str, Any]:
    """An OpenAI Responses request. Stateless (``store`` false): every turn resends the
    conversation, as for the other providers. ``max_output_tokens`` covers reasoning tokens.
    No temperature: reasoning models reject sampling settings."""
    body: dict[str, Any] = {
        "model": model,
        "instructions": _system_text(system),
        "input": _responses_input(messages),
        "max_output_tokens": max_tokens,
        "store": False,
    }
    if model.startswith(("gpt-5", "gpt-6", "o1", "o3", "o4")):  # reasoning models; gpt-4.x rejects the field
        # low/medium/high are accepted by every reasoning model; xhigh/max are not, so they map to high.
        body["reasoning"] = {"effort": _EFFORT.get(effort, "medium")}
    if tools:
        body["tools"] = [_responses_tool(tool) for tool in tools]
        body["tool_choice"] = "auto"
    elif schema is not None:
        body["text"] = {"format": {"type": "json_schema", "name": schema_name, "strict": False, "schema": schema}}
    return body


def _responses_tool(tool: Any) -> dict[str, Any]:
    function = _openai_tool(tool)["function"]
    return {
        "type": "function",
        "name": function["name"],
        "description": function.get("description", ""),
        "parameters": function.get("parameters") or {"type": "object"},
        "strict": False,
    }


def _responses_input(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for message in messages:
        text, images, tool_calls, tool_results = _split(message["content"])
        if message["role"] == "assistant":
            if text:
                items.append({"role": "assistant", "content": text})
            for call in tool_calls:
                # No item id: a stored call id would require its reasoning item to be sent too.
                items.append({"type": "function_call", "call_id": call["id"], "name": call["name"],
                              "arguments": json.dumps(call["input"])})
            continue
        # Tool results answer the previous turn's calls, so they come before any new text.
        for result in tool_results:
            items.append({"type": "function_call_output", "call_id": result["id"], "output": result["content"]})
        if text or images:
            content: list[dict[str, Any]] = []
            if text:
                content.append({"type": "input_text", "text": text})
            for media_type, data in images:
                content.append({"type": "input_image", "image_url": f"data:{media_type};base64,{data}"})
            items.append({"role": "user", "content": content})
    return items


def _from_openai(payload: dict[str, Any], model: str) -> dict[str, Any]:
    usage = payload.get("usage") or {}
    cached = int((usage.get("input_tokens_details") or {}).get("cached_tokens") or 0)
    counts = {
        # input_tokens includes cached tokens; output_tokens includes reasoning tokens.
        "input_tokens": max(0, int(usage.get("input_tokens") or 0) - cached),
        "output_tokens": int(usage.get("output_tokens") or 0),
        "cache_read_input_tokens": cached,
    }
    content: list[dict[str, Any]] = []
    refusal = None
    for item in payload.get("output") or []:
        kind = item.get("type")
        if kind == "message":
            for part in item.get("content") or []:
                if part.get("type") == "output_text" and part.get("text"):
                    content.append({"type": "text", "text": part["text"]})
                elif part.get("type") == "refusal":
                    refusal = str(part.get("refusal") or "refusal")
        elif kind == "function_call":
            arguments = item.get("arguments") or "{}"
            try:
                parsed = json.loads(arguments) if isinstance(arguments, str) else arguments
            except json.JSONDecodeError:
                parsed = {}
            content.append({
                "type": "tool_use",
                "id": str(item.get("call_id") or item.get("id") or ""),
                "name": str(item.get("name", "")),
                "input": parsed if isinstance(parsed, dict) else {},
            })
    reason = str((payload.get("incomplete_details") or {}).get("reason") or "")
    if refusal is not None or reason == "content_filter":
        return _message(model, "refusal", content, counts, category=refusal or reason)
    if any(block["type"] == "tool_use" for block in content):
        stop = "tool_use"
    elif payload.get("status") == "incomplete" and reason == "max_output_tokens":
        stop = "max_tokens"
    else:
        stop = "end_turn"
    return _message(model, stop, content, counts, category=None)


def _gemini_body(
    max_tokens: int,
    system: list[dict[str, Any]],
    messages: list[dict[str, Any]],
    tools: list[Any] | None,
    schema: dict[str, Any] | None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": _system_text(system)}]},
        "contents": _gemini_contents(messages),
        "generationConfig": {"maxOutputTokens": max_tokens},
    }
    if tools:
        body["tools"] = [{"functionDeclarations": [_gemini_tool(tool) for tool in tools]}]
    elif schema is not None:
        body["generationConfig"]["responseMimeType"] = "application/json"
        body["generationConfig"]["responseJsonSchema"] = schema
    return body


def _openai_tool(tool: Any) -> dict[str, Any]:
    if not isinstance(tool, dict):
        raise TypeError("a tool must be a dict")
    if "function" in tool:
        return tool
    return {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool.get("description", ""),
            "parameters": tool.get("input_schema") or tool.get("parameters") or {"type": "object"},
        },
    }


def _gemini_tool(tool: Any) -> dict[str, Any]:
    if not isinstance(tool, dict):
        raise TypeError("a tool must be a dict")
    if "name" in tool and "function" not in tool:
        return {
            "name": tool["name"],
            "description": tool.get("description", ""),
            "parametersJsonSchema": tool.get("input_schema") or tool.get("parameters") or {"type": "object"},
        }
    function = tool.get("function", tool)
    return {
        "name": function["name"],
        "description": function.get("description", ""),
        "parametersJsonSchema": function.get("parameters") or {"type": "object"},
    }


def _openai_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for message in messages:
        role = message["role"]
        blocks = message["content"]
        text, images, tool_calls, tool_results = _split(blocks)
        if role == "assistant":
            item: dict[str, Any] = {"role": "assistant", "content": text or None}
            if tool_calls:
                item["tool_calls"] = [
                    {
                        "id": call["id"],
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": json.dumps(call["input"]),
                        },
                    }
                    for call in tool_calls
                ]
            converted.append(item)
            continue
        if text or images:
            content: list[dict[str, Any]] = []
            if text:
                content.append({"type": "text", "text": text})
            for media_type, data in images:
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{media_type};base64,{data}"},
                })
            converted.append({"role": "user", "content": content if images else text})
        for result in tool_results:
            converted.append({
                "role": "tool",
                "tool_call_id": result["id"],
                "content": result["content"],
            })
    return converted


def _gemini_contents(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    contents: list[dict[str, Any]] = []
    names: dict[str, str] = {}
    for message in messages:
        role = "model" if message["role"] == "assistant" else "user"
        text, images, tool_calls, tool_results = _split(message["content"])
        parts: list[dict[str, Any]] = []
        if text:
            parts.append({"text": text})
        for media_type, data in images:
            parts.append({"inline_data": {"mime_type": media_type, "data": data}})
        for call in tool_calls:
            names[call["id"]] = call["name"]
            part: dict[str, Any] = {"functionCall": {"name": call["name"], "args": call["input"]}}
            if call.get("thought_signature"):
                part["thoughtSignature"] = call["thought_signature"]
            parts.append(part)
        for result in tool_results:
            parts.append({
                "functionResponse": {
                    "name": result["name"] or names.get(result["id"], result["id"]),
                    "response": {"result": result["content"]},
                }
            })
        if not parts:
            continue
        if contents and contents[-1]["role"] == role:
            # Consecutive turns of one role (e.g. the campaign block, then the case block)
            # are one Gemini turn, as the Anthropic API combines them.
            contents[-1]["parts"].extend(parts)
        else:
            contents.append({"role": role, "parts": parts})
    return contents


def _split(
    blocks: list[dict[str, Any]],
) -> tuple[str, list[tuple[str, str]], list[dict[str, Any]], list[dict[str, str]]]:
    texts: list[str] = []
    images: list[tuple[str, str]] = []
    calls: list[dict[str, Any]] = []
    results: list[dict[str, str]] = []
    for block in blocks:
        kind = block.get("type")
        if kind == "text":
            texts.append(str(block.get("text", "")))
        elif kind == "image":
            source = block.get("source") or {}
            images.append((str(source.get("media_type", "image/png")), str(source.get("data", ""))))
        elif kind == "tool_use":
            calls.append({
                "id": str(block.get("id", "")),
                "name": str(block.get("name", "")),
                "input": block.get("input") if isinstance(block.get("input"), dict) else {},
                "thought_signature": block.get("thought_signature"),
            })
        elif kind == "tool_result":
            content = block.get("content", "")
            if not isinstance(content, str):
                content = json.dumps(content)
            results.append({
                "id": str(block.get("tool_use_id", "")),
                "name": str(block.get("name", "")),
                "content": content,
            })
    return "\n".join(part for part in texts if part), images, calls, results


def _from_groq(payload: dict[str, Any], model: str) -> dict[str, Any]:
    choices = payload.get("choices") or []
    if not choices:
        return _message(model, "refusal", "", payload.get("usage") or {}, category="empty")
    choice = choices[0]
    message = choice.get("message") or {}
    finish = choice.get("finish_reason")
    stop = {"stop": "end_turn", "length": "max_tokens", "tool_calls": "tool_use"}.get(
        str(finish), "end_turn",
    )
    if finish == "content_filter":
        stop = "refusal"
    content: list[dict[str, Any]] = []
    if message.get("content"):
        content.append({"type": "text", "text": message["content"]})
    for call in message.get("tool_calls") or []:
        function = call.get("function") or {}
        arguments = function.get("arguments") or "{}"
        try:
            parsed = json.loads(arguments) if isinstance(arguments, str) else arguments
        except json.JSONDecodeError:
            parsed = {}
        if not isinstance(parsed, dict):
            parsed = {}
        content.append({
            "type": "tool_use",
            "id": str(call.get("id", "")),
            "name": str(function.get("name", "")),
            "input": parsed,
        })
    usage = payload.get("usage") or {}
    # prompt_tokens includes cached tokens (OpenAI reports them under prompt_tokens_details);
    # the Anthropic shape counts them apart. completion_tokens already includes reasoning.
    cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    return _message(
        str(payload.get("model") or model),
        stop,
        content,
        {
            "input_tokens": max(0, int(usage.get("prompt_tokens") or 0) - cached),
            "output_tokens": usage.get("completion_tokens", 0),
            "cache_read_input_tokens": cached,
        },
        category="content_filter" if stop == "refusal" else None,
    )


def _from_gemini(payload: dict[str, Any], model: str) -> dict[str, Any]:
    feedback = payload.get("promptFeedback") or {}
    if feedback.get("blockReason"):
        return _message(model, "refusal", "", _gemini_usage(payload), category=str(feedback["blockReason"]))
    candidates = payload.get("candidates") or []
    if not candidates:
        return _message(model, "refusal", "", _gemini_usage(payload), category="empty")
    candidate = candidates[0]
    finish = str(candidate.get("finishReason") or "STOP")
    stop = {"STOP": "end_turn", "MAX_TOKENS": "max_tokens"}.get(finish, "end_turn")
    if finish in ("SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"):
        stop = "refusal"
    content: list[dict[str, Any]] = []
    for index, part in enumerate((candidate.get("content") or {}).get("parts") or []):
        if part.get("text") and not part.get("thought"):
            content.append({"type": "text", "text": part["text"]})
        call = part.get("functionCall")
        if call:
            args = call.get("args") if isinstance(call.get("args"), dict) else {}
            block: dict[str, Any] = {
                "type": "tool_use",
                "id": str(call.get("id") or f"call_{index}"),
                "name": str(call.get("name", "")),
                "input": args,
            }
            # Kept on the Anthropic-shaped block (extra fields survive BetaMessage
            # and the cache) so the next turn can echo it back unchanged.
            if part.get("thoughtSignature"):
                block["thought_signature"] = str(part["thoughtSignature"])
            content.append(block)
            stop = "tool_use"
    return _message(model, stop, content, _gemini_usage(payload), category=finish if stop == "refusal" else None)


def _gemini_usage(payload: dict[str, Any]) -> dict[str, int]:
    usage = payload.get("usageMetadata") or {}
    cached = int(usage.get("cachedContentTokenCount") or 0)
    # promptTokenCount includes cached tokens; the Anthropic shape counts them apart.
    return {
        "input_tokens": max(0, int(usage.get("promptTokenCount") or 0) - cached),
        "output_tokens": int(usage.get("candidatesTokenCount") or 0) + int(usage.get("thoughtsTokenCount") or 0),
        "cache_read_input_tokens": cached,
    }


def _message(
    model: str,
    stop: str,
    content: list[dict[str, Any]] | str,
    usage: dict[str, Any],
    *,
    category: str | None,
) -> dict[str, Any]:
    if isinstance(content, str):
        blocks: list[dict[str, Any]] = [{"type": "text", "text": content}] if content else [{"type": "text", "text": ""}]
    else:
        blocks = content or [{"type": "text", "text": ""}]
    payload: dict[str, Any] = {
        "id": "msg_remote",
        "type": "message",
        "role": "assistant",
        "model": model,
        "stop_reason": stop,
        "content": blocks,
        "usage": {
            "input_tokens": int(usage.get("input_tokens") or 0),
            "output_tokens": int(usage.get("output_tokens") or 0),
            "cache_creation_input_tokens": int(usage.get("cache_creation_input_tokens") or 0),
            "cache_read_input_tokens": int(usage.get("cache_read_input_tokens") or 0),
        },
    }
    if category and stop == "refusal":
        payload["stop_details"] = {"category": category, "explanation": category}
    return payload
