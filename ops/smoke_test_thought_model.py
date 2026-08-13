#!/usr/bin/env python3
"""Run one non-sensitive request using the production thought-analysis shape."""

import asyncio
import os

from openai import AsyncOpenAI

from mind_engine import (
    THOUGHT_RESPONSE_FORMAT,
    THOUGHT_SYSTEM_PROMPT,
    build_thought_input,
    parse_thought_analysis,
)


async def main() -> None:
    model = os.getenv("OPENAI_MODEL", "gpt-5.4-mini")
    client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": THOUGHT_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": build_thought_input(
                    [("UT-SMOKE", "眠い時に浮かんだ未完成な考えを、そのまま残したい。")],
                    "UT-SMOKE",
                ),
            },
        ],
        response_format=THOUGHT_RESPONSE_FORMAT,
        reasoning_effort="low",
        max_completion_tokens=800,
        timeout=90,
    )
    analysis = parse_thought_analysis(response.choices[0].message.content or "")
    print(
        f"model={response.model} structured_fields={len(analysis)} "
        f"branches={len(analysis['expansion_branches'])}"
    )


if __name__ == "__main__":
    asyncio.run(main())
