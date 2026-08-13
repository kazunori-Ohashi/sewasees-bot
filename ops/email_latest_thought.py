"""Send the latest archived thought through the production email path."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
import sqlite3

from tdd_bot import TDDBot, THOUGHTS_DIR


def latest_interpretation():
    database = THOUGHTS_DIR / "thoughts.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            """
            SELECT thoughts.id AS thought_id,
                   thoughts.owner_id,
                   artifacts.path
            FROM artifacts
            JOIN thoughts ON thoughts.id = artifacts.thought_id
            WHERE artifacts.kind = 'interpretation'
            ORDER BY artifacts.created_at DESC
            LIMIT 1
            """
        ).fetchone()
    if row is None:
        raise RuntimeError("No archived thought interpretation exists")
    return row


async def main() -> None:
    row = latest_interpretation()
    attachment_path = Path(row["path"])
    markdown = attachment_path.read_text(encoding="utf-8")
    first_line = markdown.splitlines()[0] if markdown else "音声思考"
    title = first_line.removeprefix("# ").strip()
    bot = TDDBot()
    try:
        status = await bot._send_thought_email(
            user_id=row["owner_id"],
            thought_id=row["thought_id"],
            title=title,
            markdown=markdown,
            attachment_path=attachment_path,
        )
    finally:
        await bot.close()
    print(f"thought={row['thought_id']} email_status={status}")


if __name__ == "__main__":
    asyncio.run(main())
