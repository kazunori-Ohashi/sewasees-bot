"""Compare candidate models under the exact production v3 JSON contract."""

from __future__ import annotations

import asyncio
import os
import time

from dotenv import load_dotenv
from openai import AsyncOpenAI

from mind_engine_v3 import (
    THOUGHT_RESPONSE_FORMAT,
    THOUGHT_SYSTEM_PROMPT,
    build_thought_input,
    parse_thought_analysis,
)


TRANSCRIPT = (
    "アテンションエコノミーについて、いろいろ語り合わなければいけない。"
    "アテンションエコノミーわかってる?人の注意を引いたときにどう処理するかって話だよ。"
    "整理整頓してみて。"
)

CASES = [
    ("S1", "gpt-5.4-mini", "medium"),
    ("S2", "gpt-5.4", "medium"),
    ("S3", "gpt-4.1-mini", None),
]


async def run_case(client, label: str, model: str, effort: str | None):
    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": THOUGHT_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": build_thought_input([("UT-COMPARE", TRANSCRIPT)], "UT-COMPARE"),
            },
        ],
        "response_format": THOUGHT_RESPONSE_FORMAT,
        "max_completion_tokens": 5000,
        "timeout": 120,
    }
    if effort is not None:
        kwargs["reasoning_effort"] = effort
    started = time.monotonic()
    try:
        response = await client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        details = getattr(response.usage, "completion_tokens_details", None)
        reasoning_tokens = getattr(details, "reasoning_tokens", None)
        analysis = parse_thought_analysis(choice.message.content or "")
        return label, model, response.model, effort, round(time.monotonic() - started, 2), reasoning_tokens, analysis, ""
    except Exception as exc:
        return label, model, "", effort, round(time.monotonic() - started, 2), None, None, f"{type(exc).__name__}: {str(exc)[:300]}"


async def main() -> None:
    load_dotenv()
    client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    results = await asyncio.gather(
        *(run_case(client, label, model, effort) for label, model, effort in CASES)
    )
    for label, requested, actual, effort, seconds, reasoning, analysis, error in results:
        print(f"===== {label} =====")
        print(f"requested={requested} actual={actual or '-'} effort={effort or 'n/a'} seconds={seconds} reasoning_tokens={reasoning}")
        if error:
            print(error)
            print()
            continue
        print(f"TITLE: {analysis['title']}")
        print(f"THESIS: {analysis['thesis']}")
        print(f"RESPONSE: {analysis['intellectual_response']}")
        print("IMPLICATIONS:")
        for item in analysis["derived_implications"]:
            print(f"- {item}")
        print("COUNTERPOINTS:")
        for item in analysis["counterpoints"]:
            print(f"- {item}")
        print()


if __name__ == "__main__":
    asyncio.run(main())
