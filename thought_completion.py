"""Reliable structured completion for thought cultivation."""

from __future__ import annotations

import logging

from mind_engine_v3 import (
    THOUGHT_RESPONSE_FORMAT,
    THOUGHT_SYSTEM_PROMPT,
    build_thought_input,
    parse_thought_analysis,
)


logger = logging.getLogger(__name__)


def _response_metadata(completion) -> tuple[str, int | None]:
    choice = completion.choices[0]
    finish_reason = str(getattr(choice, "finish_reason", None))
    usage = getattr(completion, "usage", None)
    details = getattr(usage, "completion_tokens_details", None)
    reasoning_tokens = getattr(details, "reasoning_tokens", None)
    return finish_reason, reasoning_tokens


async def generate_thought_analysis(client, *, model: str, context, utterance_id: str):
    """Return a parsed structured response, retrying empty/incomplete outputs once."""
    prompt = build_thought_input(context, utterance_id)
    attempts = (
        ("low", 3200),
        ("medium", 5000),
    )
    last_error: Exception | None = None

    for attempt_number, (reasoning_effort, token_limit) in enumerate(attempts, 1):
        completion = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": THOUGHT_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            response_format=THOUGHT_RESPONSE_FORMAT,
            reasoning_effort=reasoning_effort,
            max_completion_tokens=token_limit,
            timeout=120,
        )
        raw_analysis = completion.choices[0].message.content or ""
        finish_reason, reasoning_tokens = _response_metadata(completion)

        if not raw_analysis.strip():
            last_error = ValueError("OpenAI returned an empty structured response")
            logger.warning(
                "Empty thought response attempt=%s finish_reason=%s reasoning_tokens=%s",
                attempt_number,
                finish_reason,
                reasoning_tokens,
            )
            continue

        try:
            analysis = parse_thought_analysis(raw_analysis)
        except (ValueError, TypeError) as exc:
            last_error = exc
            logger.warning(
                "Invalid thought response attempt=%s finish_reason=%s reasoning_tokens=%s",
                attempt_number,
                finish_reason,
                reasoning_tokens,
            )
            continue

        logger.info(
            "Thought response accepted attempt=%s finish_reason=%s reasoning_tokens=%s",
            attempt_number,
            finish_reason,
            reasoning_tokens,
        )
        return completion, raw_analysis, analysis

    raise RuntimeError("OpenAI returned no usable structured thought response") from last_error
