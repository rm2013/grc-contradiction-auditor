"""Small helpers shared by the live and mock agent implementations."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any


def extract_json_object(content: str) -> dict[str, Any]:
    """Extract the first JSON object from an LLM response."""
    if not content or not content.strip():
        raise ValueError("LLM returned an empty response")
    cleaned = content.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        cleaned = fenced.group(1).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM response did not contain a JSON object")
    try:
        payload = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM returned invalid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("LLM JSON root must be an object")
    return payload


def findings_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw = payload.get("findings", [])
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        raise ValueError("JSON field 'findings' must be a list")
    return [item for item in raw if isinstance(item, dict)]


def _read_usage_value(source: Any, paths: list[tuple[str, ...]]) -> int:
    for path in paths:
        current = source
        for part in path:
            if isinstance(current, dict):
                current = current.get(part)
            else:
                current = getattr(current, part, None)
            if current is None:
                break
        if current is not None:
            try:
                return int(current)
            except (TypeError, ValueError):
                continue
    return 0


def extract_usage(usage: Any) -> tuple[int, int, int]:
    """Return (input_tokens, cached_tokens, output_tokens) across provider shapes."""
    if usage is None:
        return 0, 0, 0
    if hasattr(usage, "model_dump"):
        usage = usage.model_dump()
    input_tokens = _read_usage_value(
        usage,
        [
            ("prompt_tokens",),
            ("input_tokens",),
            ("usage", "prompt_tokens"),
            ("usage", "input_tokens"),
        ],
    )
    output_tokens = _read_usage_value(
        usage,
        [
            ("completion_tokens",),
            ("output_tokens",),
            ("usage", "completion_tokens"),
            ("usage", "output_tokens"),
        ],
    )
    cached_tokens = _read_usage_value(
        usage,
        [
            ("prompt_tokens_details", "cached_tokens"),
            ("input_tokens_details", "cached_tokens"),
            ("cache_read_input_tokens",),
            ("prompt_cache_hit_tokens",),
            ("usage", "prompt_tokens_details", "cached_tokens"),
            ("usage", "cache_read_input_tokens"),
        ],
    )
    cached_tokens = min(max(0, cached_tokens), max(0, input_tokens))
    return max(0, input_tokens), cached_tokens, max(0, output_tokens)


def preview(value: str, limit: int = 220) -> str:
    compact = re.sub(r"\s+", " ", value).strip()
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "..."


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def clamp_confidence(value: Any) -> float:
    return max(0.0, min(1.0, safe_float(value, 0.0)))


def _content_to_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        for key in ("text", "content"):
            if isinstance(content.get(key), str):
                return content[key]
        return ""
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            text = _content_to_text(item)
            if text:
                parts.append(text)
        return "\n".join(parts)
    text = getattr(content, "text", None)
    return text if isinstance(text, str) else ""


def message_text(message: Any) -> str:
    """Return usable text, including a JSON answer left in a reasoning field."""
    content = _content_to_text(getattr(message, "content", None)).strip()
    if content:
        return content
    for attribute in ("reasoning_content", "reasoning"):
        reasoning = _content_to_text(getattr(message, attribute, None)).strip()
        if "{" in reasoning and "}" in reasoning:
            return reasoning
    return ""


@dataclass(slots=True)
class CompletionOutcome:
    content: str
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    latency_ms: int
    finish_reason: str | None
    attempts: int


def run_chat_completion(
    *,
    client: Any,
    model: str,
    messages: list[dict[str, str]],
    max_tokens: int,
    temperature: float | None = None,
) -> CompletionOutcome:
    """Call an OpenAI-compatible chat endpoint with one empty-response retry.

    Some long-context/reasoning models return an empty ``content`` field when
    the output budget is exhausted. Retrying once with a larger budget and a
    terse instruction recovers those runs without silently accepting a blank
    audit. The final error carries finish-reason and usage diagnostics.
    """
    started = time.perf_counter()
    total_input = 0
    total_cached = 0
    total_output = 0
    attempts = 0
    current_messages = [dict(message) for message in messages]
    current_max_tokens = max_tokens
    last_finish_reason: str | None = None
    last_refusal: str | None = None

    for attempt in range(2):
        attempts = attempt + 1
        request: dict[str, Any] = {
            "model": model,
            "messages": current_messages,
            "max_tokens": current_max_tokens,
        }
        if temperature is not None:
            request["temperature"] = temperature
        completion = client.chat.completions.create(**request)
        choices = getattr(completion, "choices", None) or []
        if not choices:
            raise RuntimeError("LLM returned no choices")
        choice = choices[0]
        message = choice.message
        input_tokens, cached_tokens, output_tokens = extract_usage(
            getattr(completion, "usage", None)
        )
        total_input += input_tokens
        total_cached += cached_tokens
        total_output += output_tokens
        last_finish_reason = getattr(choice, "finish_reason", None)
        last_refusal = getattr(message, "refusal", None)

        content = message_text(message)
        if content:
            return CompletionOutcome(
                content=content,
                input_tokens=total_input,
                cached_tokens=min(total_cached, total_input),
                output_tokens=total_output,
                latency_ms=int((time.perf_counter() - started) * 1000),
                finish_reason=last_finish_reason,
                attempts=attempts,
            )

        can_retry = attempt == 0 and last_finish_reason != "content_filter" and not last_refusal
        if not can_retry:
            break

        current_max_tokens = min(32_000, max(12_000, current_max_tokens * 2))
        retry_messages = [dict(message) for message in messages]
        for index in range(len(retry_messages) - 1, -1, -1):
            if retry_messages[index].get("role") == "user":
                retry_messages[index]["content"] = (
                    retry_messages[index].get("content", "").rstrip()
                    + "\n\nIMPORTANT: The previous response was empty. Return ONLY the JSON object now, "
                    "with no preamble or explanation."
                )
                break
        else:
            retry_messages.append(
                {
                    "role": "user",
                    "content": "Return ONLY the JSON object now, with no preamble or explanation.",
                }
            )
        current_messages = retry_messages

    refusal_note = f", refusal={last_refusal!r}" if last_refusal else ""
    raise RuntimeError(
        "LLM returned an empty response after "
        f"{attempts} attempt(s) (finish_reason={last_finish_reason!r}{refusal_note}, "
        f"max_tokens={current_max_tokens}, output_tokens={total_output}). "
        "Increase LLM_MAX_OUTPUT_TOKENS, reduce the requested finding count, or verify the "
        "configured model supports this prompt."
    )
