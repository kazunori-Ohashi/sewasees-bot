from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from mind_store import ThoughtStore
from tests.fakes_v4 import FakeTwoStageCompletions
from tests.test_voice_thoughts import FakeAttachment, FakeMessage, FakeTranscriptions
from voice_thoughts import handle_voice_thought


class FakeThoughtEmailSender:
    def __init__(self, *, fail: bool = False):
        self.fail = fail
        self.calls = []

    async def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("SMTP test failure")
        return "sent"


class VoiceThoughtEmailTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.store = ThoughtStore(Path(self.temporary_directory.name) / "thoughts")
        self.email_sender = FakeThoughtEmailSender()
        self.bot = SimpleNamespace(
            thought_store=self.store,
            thought_locks={},
            thought_email_sender=self.email_sender,
            openai_client=SimpleNamespace(
                audio=SimpleNamespace(transcriptions=FakeTranscriptions()),
                chat=SimpleNamespace(completions=FakeTwoStageCompletions()),
            ),
        )

    async def asyncTearDown(self):
        self.temporary_directory.cleanup()

    async def process(self):
        message = FakeMessage(FakeAttachment())
        await handle_voice_thought(
            self.bot,
            message,
            message.attachments[0],
            reasoning_model="gpt-5.4",
            coding_model="gpt-5.4-mini",
            transcription_model="whisper-1",
            max_source_bytes=1024,
        )
        return message

    async def test_complete_markdown_is_emailed_after_archive(self):
        message = await self.process()

        self.assertEqual(self.store.counts(), (1, 1, 5))
        self.assertEqual(len(self.email_sender.calls), 1)
        call = self.email_sender.calls[0]
        self.assertIn("## 知的応答", call["markdown"])
        self.assertTrue(call["attachment_path"].is_file())
        self.assertIn("メール**：送信済み", message.responses[0].content)

    async def test_email_failure_does_not_turn_archive_into_failure(self):
        self.email_sender.fail = True
        message = await self.process()

        self.assertEqual(self.store.counts(), (1, 1, 5))
        self.assertIn("送信失敗（記録は保存済み）", message.responses[0].content)
        self.assertNotIn("文字起こしまたは思考整理に失敗", message.responses[0].content)


if __name__ == "__main__":
    unittest.main()
