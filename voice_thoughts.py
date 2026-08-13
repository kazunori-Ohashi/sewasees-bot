"""Discord voice-message ingestion for the append-only thought archive."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from mind_engine_v4 import analysis_markdown, discord_summary
from thought_pipeline import generate_thought


logger = logging.getLogger(__name__)

_AUDIO_SUFFIXES = {
    ".aac",
    ".flac",
    ".m4a",
    ".mp3",
    ".mpga",
    ".oga",
    ".ogg",
    ".opus",
    ".wav",
}


def find_voice_attachment(message):
    """Return the first audio attachment, including Discord voice messages."""
    for attachment in getattr(message, "attachments", []):
        content_type = (getattr(attachment, "content_type", None) or "").lower()
        suffix = Path(getattr(attachment, "filename", "")).suffix.lower()
        if content_type.startswith("audio/") or suffix in _AUDIO_SUFFIXES:
            return attachment
    return None


async def _edit_or_send(message, response_message, content: str):
    # Discord regular messages allow at most 2,000 characters.
    if len(content) > 1990:
        content = content[:1989] + "…"
    if response_message is not None:
        await response_message.edit(content=content)
        return response_message
    return await message.reply(content, mention_author=False)


async def handle_voice_thought(
    bot,
    message,
    attachment,
    *,
    reasoning_model: str,
    coding_model: str,
    transcription_model: str,
    max_source_bytes: int,
) -> None:
    """Save source first, then create versioned transcript and AI derivatives."""
    reply_to_message_id = getattr(getattr(message, "reference", None), "message_id", None)
    continue_thought_id = bot.thought_store.resolve_thought(
        reply_to_message_id, message.author.id
    )

    if getattr(attachment, "size", 0) > max_source_bytes:
        await message.reply(
            f"❌ 原音声が保存上限（{max_source_bytes // 1024 // 1024}MB）を超えています。",
            mention_author=False,
        )
        return

    source_bytes = await attachment.read()
    stored = bot.thought_store.save_source(
        owner_id=message.author.id,
        channel_id=message.channel.id,
        message_id=message.id,
        reply_to_message_id=reply_to_message_id,
        original_filename=attachment.filename,
        content_type=getattr(attachment, "content_type", None),
        content=source_bytes,
        continue_thought_id=continue_thought_id,
    )

    response_message = None
    try:
        action = "続きを保存" if stored.is_continuation else "新しい原型を保存"
        response_message = await message.reply(
            f"✅ **{action}しました：`{stored.thought_id}`**\n文字起こしと思考の整理をしています…",
            mention_author=False,
        )
        bot.thought_store.link_message(response_message.id, stored.thought_id)
    except Exception:
        logger.exception("Original voice was saved but acknowledgement failed")

    lock = bot.thought_locks.setdefault(stored.thought_id, asyncio.Lock())
    async with lock:
        try:
            with stored.source_path.open("rb") as audio_file:
                transcription = await bot.openai_client.audio.transcriptions.create(
                    model=transcription_model,
                    file=audio_file,
                    timeout=120,
                )
            transcript = (transcription.text or "").strip()
            if not transcript:
                raise ValueError("Transcription was empty")

            bot.thought_store.add_artifact(
                thought_id=stored.thought_id,
                utterance_id=stored.utterance_id,
                kind="transcript_raw",
                content=transcript + "\n",
                model=transcription_model,
                extension=".txt",
            )

            context = bot.thought_store.transcript_context(stored.thought_id)
            generation = await generate_thought(
                bot.openai_client,
                reasoning_model=reasoning_model,
                coding_model=coding_model,
                context=context,
                utterance_id=stored.utterance_id,
            )
            analysis = generation.analysis
            bot.thought_store.add_artifact(
                thought_id=stored.thought_id,
                utterance_id=stored.utterance_id,
                kind="intellectual_response",
                content=generation.intellectual_response + "\n",
                model=generation.reasoning_completion.model,
            )
            bot.thought_store.add_artifact(
                thought_id=stored.thought_id,
                utterance_id=stored.utterance_id,
                kind="analysis_response",
                content=generation.raw_coding + "\n",
                model=generation.coding_completion.model,
                extension=".json",
            )
            bot.thought_store.add_artifact(
                thought_id=stored.thought_id,
                utterance_id=stored.utterance_id,
                kind="faithful_rendering",
                content=analysis["faithful_rendering"] + "\n",
                model=generation.coding_completion.model,
            )
            full_markdown = analysis_markdown(analysis)
            interpretation_path = bot.thought_store.add_artifact(
                thought_id=stored.thought_id,
                utterance_id=stored.utterance_id,
                kind="interpretation",
                content=full_markdown,
                model=(f"{generation.reasoning_completion.model} + "
                       f"{generation.coding_completion.model}"),
            )

            email_status = None
            email_sender = getattr(bot, "thought_email_sender", None)
            if callable(email_sender):
                try:
                    email_status = await email_sender(
                        user_id=message.author.id,
                        thought_id=stored.thought_id,
                        title=analysis["title"],
                        markdown=full_markdown,
                        attachment_path=interpretation_path,
                    )
                    logger.info(
                        "Thought email status=%s thought_id=%s",
                        email_status, stored.thought_id,
                    )
                except Exception:
                    email_status = "failed"
                    logger.exception(
                        "Thought email failed without affecting archive thought_id=%s",
                        stored.thought_id,
                    )

            summary = discord_summary(
                stored.thought_id, analysis, stored.is_continuation
            )
            email_labels = {
                "sent": "📧 **メール**：送信済み",
                "not_registered": "📧 **メール**：送信先未登録",
                "failed": "📧 **メール**：送信失敗（記録は保存済み）",
            }
            if email_status in email_labels:
                summary = summary.replace(
                    "\n", f"\n{email_labels[email_status]}\n", 1
                )
            response_message = await _edit_or_send(
                message, response_message, summary
            )
            bot.thought_store.link_message(response_message.id, stored.thought_id)
            logger.info(
                "Voice thought processed thought_id=%s utterance_id=%s continuation=%s",
                stored.thought_id,
                stored.utterance_id,
                stored.is_continuation,
            )
        except Exception:
            logger.exception(
                "Voice thought derivative processing failed thought_id=%s utterance_id=%s",
                stored.thought_id,
                stored.utterance_id,
            )
            response_message = await _edit_or_send(
                message,
                response_message,
                (
                    f"⚠️ **原型は保存済みです：`{stored.thought_id}`**\n"
                    "文字起こしまたは思考整理に失敗しました。原音声は削除されていません。"
                ),
            )
            bot.thought_store.link_message(response_message.id, stored.thought_id)
