"""Exercise the current response contract with a previously weak sleep note."""

from __future__ import annotations

import asyncio
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

from mind_engine_v3 import discord_summary
from thought_completion import generate_thought_analysis


TRANSCRIPT = (
    "睡眠について考えなければいけないね 能やったらちゃんと寝れるかということと"
    "睡眠を継続できるかこの2つはとても大事じゃね"
)


async def main() -> None:
    load_dotenv()
    client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    completion, _, analysis = await generate_thought_analysis(
        client,
        model=os.getenv("OPENAI_MODEL", "gpt-5.4-mini"),
        context=[("UT-SLEEP", TRANSCRIPT)],
        utterance_id="UT-SLEEP",
    )
    print(f"model={completion.model}")
    print(discord_summary("MS-SLEEP", analysis, False))


if __name__ == "__main__":
    asyncio.run(main())
