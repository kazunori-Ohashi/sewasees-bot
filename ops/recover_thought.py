"""Re-run derivatives for a preserved thought and update its Discord response."""

from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path
import sqlite3

import aiohttp
from dotenv import load_dotenv
from openai import AsyncOpenAI

from mind_engine_v4 import analysis_markdown, discord_summary
from mind_store import ThoughtStore
from thought_pipeline import generate_thought


def recovery_target(store: ThoughtStore, thought_id: str):
    with sqlite3.connect(store.db_path) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            """
            SELECT thoughts.channel_id,
                   utterances.id AS utterance_id,
                   message_links.message_id AS response_message_id
            FROM thoughts
            JOIN utterances ON utterances.thought_id = thoughts.id
            JOIN message_links
              ON message_links.thought_id = thoughts.id
             AND message_links.role = 'bot_response'
            WHERE thoughts.id = ?
            ORDER BY utterances.created_at DESC, message_links.created_at DESC
            LIMIT 1
            """,
            (thought_id,),
        ).fetchone()
    if row is None:
        raise KeyError(f"No recoverable thought or Discord response: {thought_id}")
    return row


async def update_discord_message(channel_id: str, message_id: str, content: str) -> None:
    token = os.environ["DISCORD_TOKEN"]
    url = f"https://discord.com/api/v10/channels/{channel_id}/messages/{message_id}"
    headers = {"Authorization": f"Bot {token}"}
    async with aiohttp.ClientSession(headers=headers) as session:
        async with session.patch(url, json={"content": content}) as response:
            if response.status >= 400:
                detail = (await response.text())[:300]
                raise RuntimeError(f"Discord update failed: HTTP {response.status}: {detail}")


async def recover(thought_id: str) -> None:
    load_dotenv()
    store = ThoughtStore(Path(os.getenv("STATE_DIR", ".")) / "thoughts")
    target = recovery_target(store, thought_id)
    context = store.transcript_context(thought_id)
    if not context:
        raise RuntimeError(f"No transcript available for {thought_id}")

    client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    generation = await generate_thought(
        client,
        reasoning_model=os.getenv("THOUGHT_REASONING_MODEL", "gpt-5.4"),
        coding_model=os.getenv("THOUGHT_CODING_MODEL", "gpt-5.4-mini"),
        context=context,
        utterance_id=target["utterance_id"],
    )
    analysis = generation.analysis
    store.add_artifact(
        thought_id=thought_id,
        utterance_id=target["utterance_id"],
        kind="intellectual_response",
        content=generation.intellectual_response + "\n",
        model=generation.reasoning_completion.model,
    )
    store.add_artifact(
        thought_id=thought_id,
        utterance_id=target["utterance_id"],
        kind="analysis_response",
        content=generation.raw_coding + "\n",
        model=generation.coding_completion.model,
        extension=".json",
    )
    store.add_artifact(
        thought_id=thought_id,
        utterance_id=target["utterance_id"],
        kind="faithful_rendering",
        content=analysis["faithful_rendering"] + "\n",
        model=generation.coding_completion.model,
    )
    store.add_artifact(
        thought_id=thought_id,
        utterance_id=target["utterance_id"],
        kind="interpretation",
        content=analysis_markdown(analysis),
        model=(f"{generation.reasoning_completion.model} + "
               f"{generation.coding_completion.model}"),
    )

    summary = discord_summary(thought_id, analysis, False)
    if len(summary) > 1990:
        summary = summary[:1989] + "…"
    await update_discord_message(
        target["channel_id"], target["response_message_id"], summary
    )
    print(
        f"recovered thought={thought_id} reasoning={generation.reasoning_completion.model} coding={generation.coding_completion.model} "
        f"discord_message={target['response_message_id']}"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("thought_id")
    args = parser.parse_args()
    asyncio.run(recover(args.thought_id))


if __name__ == "__main__":
    main()
