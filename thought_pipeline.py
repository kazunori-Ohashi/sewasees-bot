"""Two-stage thought processing: full-model reasoning, then mini-model indexing."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from mind_engine_v4 import (
    CODING_RESPONSE_FORMAT,
    CODING_SYSTEM_PROMPT,
    THINKING_SYSTEM_PROMPT,
    build_coding_input,
    build_thinking_input,
    parse_coding_analysis,
)


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ThoughtGeneration:
    reasoning_completion: object
    coding_completion: object
    intellectual_response: str
    raw_coding: str
    analysis: dict


def _metadata(completion) -> tuple[str, int | None]:
    choice = completion.choices[0]
    usage = getattr(completion, "usage", None)
    details = getattr(usage, "completion_tokens_details", None)
    return str(getattr(choice, "finish_reason", None)), getattr(details, "reasoning_tokens", None)


async def _generate_reasoning(client, *, model: str, prompt: str):
    last_error: Exception | None = None
    for attempt, token_limit in enumerate((5000, 7000), 1):
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": THINKING_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            reasoning_effort="medium",
            max_completion_tokens=token_limit,
            timeout=150,
        )
        content = (completion.choices[0].message.content or "").strip()
        finish_reason, reasoning_tokens = _metadata(completion)
        if len(content) >= 200:
            logger.info(
                "Intellectual response accepted attempt=%s model=%s finish_reason=%s reasoning_tokens=%s chars=%s",
                attempt, completion.model, finish_reason, reasoning_tokens, len(content),
            )
            return completion, content
        last_error = ValueError("Intellectual response was empty or too short")
        logger.warning(
            "Weak intellectual response attempt=%s model=%s finish_reason=%s reasoning_tokens=%s chars=%s",
            attempt, completion.model, finish_reason, reasoning_tokens, len(content),
        )
    raise RuntimeError("OpenAI returned no usable intellectual response") from last_error


async def _generate_coding(
    client, *, model: str, prompt: str, intellectual_response: str
):
    last_error: Exception | None = None
    for attempt, (effort, token_limit) in enumerate((("low", 3200), ("medium", 5000)), 1):
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": CODING_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            response_format=CODING_RESPONSE_FORMAT,
            reasoning_effort=effort,
            max_completion_tokens=token_limit,
            timeout=120,
        )
        raw = completion.choices[0].message.content or ""
        finish_reason, reasoning_tokens = _metadata(completion)
        try:
            if not raw.strip():
                raise ValueError("Empty coding response")
            analysis = parse_coding_analysis(raw, intellectual_response)
        except (ValueError, TypeError) as exc:
            last_error = exc
            logger.warning(
                "Invalid coding response attempt=%s model=%s finish_reason=%s reasoning_tokens=%s",
                attempt, completion.model, finish_reason, reasoning_tokens,
            )
            continue
        logger.info(
            "Thought index accepted attempt=%s model=%s finish_reason=%s reasoning_tokens=%s",
            attempt, completion.model, finish_reason, reasoning_tokens,
        )
        return completion, raw, analysis
    raise RuntimeError("OpenAI returned no usable thought index") from last_error


async def generate_thought(
    client,
    *,
    reasoning_model: str,
    coding_model: str,
    context,
    utterance_id: str,
) -> ThoughtGeneration:
    reasoning_completion, intellectual_response = await _generate_reasoning(
        client,
        model=reasoning_model,
        prompt=build_thinking_input(context, utterance_id),
    )
    coding_completion, raw_coding, analysis = await _generate_coding(
        client,
        model=coding_model,
        prompt=build_coding_input(context, utterance_id, intellectual_response),
        intellectual_response=intellectual_response,
    )
    return ThoughtGeneration(
        reasoning_completion=reasoning_completion,
        coding_completion=coding_completion,
        intellectual_response=intellectual_response,
        raw_coding=raw_coding,
        analysis=analysis,
    )
