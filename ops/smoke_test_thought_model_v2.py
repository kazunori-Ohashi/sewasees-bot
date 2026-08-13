"""Run the regression utterance through the current thought-cultivation contract."""

import asyncio
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

from mind_engine_v3 import (
    THOUGHT_RESPONSE_FORMAT,
    THOUGHT_SYSTEM_PROMPT,
    build_thought_input,
    discord_summary,
    parse_thought_analysis,
)


REGRESSION_TRANSCRIPT = (
    "アネマのマインドショットガン、これはやはりいろいろな知識を手に入れて"
    "おいた方が、その上で寝た上で、睡眠中に整理された結果っていうのが、"
    "あっちこっちに跳ね返っていって、いろんなアイデアが出るっていうふうに"
    "考えたほうがいいのかな。"
)


async def main() -> None:
    load_dotenv()
    client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    completion = await client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-5.4-mini"),
        messages=[
            {"role": "system", "content": THOUGHT_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": build_thought_input(
                    [("UT-REGRESSION", REGRESSION_TRANSCRIPT)], "UT-REGRESSION"
                ),
            },
        ],
        response_format=THOUGHT_RESPONSE_FORMAT,
        reasoning_effort="medium",
        max_completion_tokens=2800,
        timeout=90,
    )
    analysis = parse_thought_analysis(completion.choices[0].message.content or "")
    print(f"model={completion.model}")
    print(discord_summary("MS-REGRESSION", analysis, False))


if __name__ == "__main__":
    asyncio.run(main())
