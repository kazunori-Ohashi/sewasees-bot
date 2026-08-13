import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from mind_store import ThoughtStore
from voice_thoughts import find_voice_attachment, handle_voice_thought
from tests.fakes_v4 import FakeTwoStageCompletions


class FakeResponseMessage:
    next_id = 900

    def __init__(self, content):
        self.id = FakeResponseMessage.next_id
        FakeResponseMessage.next_id += 1
        self.content = content

    async def edit(self, *, content):
        self.content = content
        return self


class FakeMessage:
    def __init__(self, attachment, *, message_id=100, reference_id=None):
        self.id = message_id
        self.author = SimpleNamespace(id=42)
        self.channel = SimpleNamespace(id=7)
        self.attachments = [attachment]
        self.reference = (
            SimpleNamespace(message_id=reference_id) if reference_id is not None else None
        )
        self.responses = []

    async def reply(self, content, mention_author=False):
        response = FakeResponseMessage(content)
        self.responses.append(response)
        return response


class FakeAttachment:
    filename = "voice-message.ogg"
    content_type = "audio/ogg"
    size = 11

    async def read(self):
        return b"voice bytes"


class FakeTranscriptions:
    async def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(text="眠い時に浮かんだ、まだ形になっていない考え。")


class LegacyFakeCompletions:
    async def create(self, **kwargs):
        self.kwargs = kwargs
        payload = {
            "faithful_rendering": "眠い時に浮かんだ、まだ形になっていない考え。",
            "transcription_corrections": [],
            "record_type": "hypothesis",
            "title": "未完成な着想の保存",
            "thesis": "未完成な着想そのものを残したい。",
            "intellectual_response": "未完成な断片は、完成した文章より発想時の連想経路を残しやすい。",
            "distinctions": ["完成度と発生時の情報量"],
            "causal_or_logical_model": ["即時記録→連想経路の保存"],
            "derived_implications": ["整形前の断片も検索対象にする"],
            "counterpoints": ["断片だけでは後から意味を復元できない場合がある"],
            "codes": {"concepts": ["発散的思考"], "variables": ["完成度"], "relations": ["即時記録→保存"], "tags": ["記憶"]},
            "connection_to_prior": "",
            "next_probe": "その考えで最初に引っかかった言葉は何ですか？",
        }
        return SimpleNamespace(
            model="gpt-5.4-mini-test",
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))],
        )


class VoiceThoughtFlowTests(unittest.IsolatedAsyncioTestCase):
    def test_video_attachment_is_not_automatic_voice_input(self):
        video = SimpleNamespace(filename="clip.mp4", content_type="video/mp4")
        message = SimpleNamespace(attachments=[video])
        self.assertIsNone(find_voice_attachment(message))

    async def asyncSetUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.store = ThoughtStore(Path(self.temporary_directory.name) / "thoughts")
        transcriptions = FakeTranscriptions()
        completions = FakeTwoStageCompletions()
        self.bot = SimpleNamespace(
            thought_store=self.store,
            thought_locks={},
            openai_client=SimpleNamespace(
                audio=SimpleNamespace(transcriptions=transcriptions),
                chat=SimpleNamespace(completions=completions),
            ),
        )

    async def asyncTearDown(self):
        self.temporary_directory.cleanup()

    async def test_voice_is_saved_before_derivatives_and_reported(self):
        attachment = FakeAttachment()
        message = FakeMessage(attachment)

        self.assertIs(find_voice_attachment(message), attachment)
        await handle_voice_thought(
            self.bot,
            message,
            attachment,
            reasoning_model="gpt-5.4",
            coding_model="gpt-5.4-mini",
            transcription_model="whisper-1",
            max_source_bytes=1024,
        )

        self.assertEqual(self.store.counts(), (1, 1, 5))
        self.assertIn("原音声と生の文字起こしは、そのまま別保存", message.responses[0].content)
        sources = list((self.store.items_dir).glob("**/source.ogg"))
        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0].read_bytes(), b"voice bytes")

    async def test_reply_to_bot_response_continues_thought(self):
        first = FakeMessage(FakeAttachment(), message_id=100)
        await handle_voice_thought(
            self.bot,
            first,
            first.attachments[0],
            reasoning_model="gpt-5.4",
            coding_model="gpt-5.4-mini",
            transcription_model="whisper-1",
            max_source_bytes=1024,
        )
        second = FakeMessage(
            FakeAttachment(),
            message_id=101,
            reference_id=first.responses[0].id,
        )
        await handle_voice_thought(
            self.bot,
            second,
            second.attachments[0],
            reasoning_model="gpt-5.4",
            coding_model="gpt-5.4-mini",
            transcription_model="whisper-1",
            max_source_bytes=1024,
        )

        self.assertEqual(self.store.counts(), (1, 2, 10))
        self.assertIn("続きを原型へ追加", second.responses[0].content)


if __name__ == "__main__":
    unittest.main()
