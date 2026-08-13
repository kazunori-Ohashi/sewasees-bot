"""Run the production two-stage pipeline against the regression thought."""

from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

from mind_engine_v4 import discord_summary
from thought_pipeline import generate_thought


TRANSCRIPT = (
    "アテンションエコノミーについて、いろいろ語り合わなければいけない。"
    "アテンションエコノミーわかってる?人の注意を引いたときにどう処理するかって話だよ。"
    "整理整頓してみて。"
)


async def main() -> None:
    load_dotenv()
    client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    result = await generate_thought(
        client,
        reasoning_model=os.getenv("THOUGHT_REASONING_MODEL", "gpt-5.4"),
        coding_model=os.getenv("THOUGHT_CODING_MODEL", "gpt-5.4-mini"),
        context=[("UT-REGRESSION", TRANSCRIPT)],
        utterance_id="UT-REGRESSION",
    )
    print(f"reasoning_model={result.reasoning_completion.model}")
    print(f"coding_model={result.coding_completion.model}")
    print(f"reasoning_chars={len(result.intellectual_response)}")
    print("===== INTELLECTUAL RESPONSE =====")
    print(result.intellectual_response)
    print("===== DISCORD SUMMARY =====")
    print(discord_summary("MS-REGRESSION", result.analysis, False))


if __name__ == "__main__":
    asyncio.run(main())
