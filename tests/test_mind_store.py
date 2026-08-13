import hashlib
from pathlib import Path
import tempfile
import unittest

from mind_engine_v2 import analysis_markdown, build_thought_input, discord_summary
from mind_store import ThoughtStore


class ThoughtStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.store = ThoughtStore(Path(self.temporary_directory.name) / "thoughts")

    def tearDown(self):
        self.temporary_directory.cleanup()

    def save(self, message_id="100", continuation=None):
        return self.store.save_source(
            owner_id="42",
            channel_id="7",
            message_id=message_id,
            reply_to_message_id=None,
            original_filename="voice-message.ogg",
            content_type="audio/ogg",
            content=b"immutable voice bytes",
            continue_thought_id=continuation,
        )

    def test_source_is_preserved_when_derivatives_are_added(self):
        stored = self.save()
        original = stored.source_path.read_bytes()
        digest = hashlib.sha256(original).hexdigest()

        transcript = self.store.add_artifact(
            thought_id=stored.thought_id,
            utterance_id=stored.utterance_id,
            kind="transcript_raw",
            content="逐語記録\n",
            model="whisper-1",
            extension=".txt",
        )
        interpretation = self.store.add_artifact(
            thought_id=stored.thought_id,
            utterance_id=stored.utterance_id,
            kind="interpretation",
            content="# AIによる解釈\n",
            model="gpt-5.4-mini",
        )

        self.assertEqual(stored.source_path.read_bytes(), original)
        self.assertEqual(hashlib.sha256(stored.source_path.read_bytes()).hexdigest(), digest)
        self.assertNotEqual(transcript, stored.source_path)
        self.assertNotEqual(interpretation, stored.source_path)
        self.assertEqual(self.store.counts(), (1, 1, 2))

    def test_reply_link_continues_same_thought(self):
        first = self.save()
        self.store.link_message("900", first.thought_id)
        resolved = self.store.resolve_thought("900", "42")
        second = self.save(message_id="101", continuation=resolved)

        self.assertTrue(second.is_continuation)
        self.assertEqual(second.thought_id, first.thought_id)
        self.assertEqual(self.store.counts()[:2], (1, 2))

    def test_duplicate_discord_message_is_idempotent(self):
        first = self.save()
        second = self.save()

        self.assertEqual(first.utterance_id, second.utterance_id)
        self.assertEqual(self.store.counts()[:2], (1, 1))

    def test_transcript_context_is_chronological(self):
        first = self.save()
        self.store.add_artifact(
            thought_id=first.thought_id,
            utterance_id=first.utterance_id,
            kind="transcript_raw",
            content="最初の発話",
            model="whisper-1",
            extension=".txt",
        )
        second = self.save(message_id="101", continuation=first.thought_id)
        self.store.add_artifact(
            thought_id=second.thought_id,
            utterance_id=second.utterance_id,
            kind="transcript_raw",
            content="続きの発話",
            model="whisper-1",
            extension=".txt",
        )

        self.assertEqual(
            [text for _, text in self.store.transcript_context(first.thought_id)],
            ["最初の発話", "続きの発話"],
        )


class ThoughtRenderingTests(unittest.TestCase):
    def setUp(self):
        self.analysis = {
            "faithful_rendering": "忠実に整えた発話",
            "core": "思考の核",
            "transcription_corrections": ["誤認識の補正"],
            "developed_thought": "AIが着想を一段進めた本文",
            "knowledge_connections": ["接続する概念"],
            "productive_tensions": ["残すべき飛躍"],
            "next_paths": ["哲学", "設計", "反論"],
            "connection_to_prior": "前の発話との接続",
            "question": "どこを続けますか？",
        }

    def test_labels_keep_human_and_ai_content_separate(self):
        markdown = analysis_markdown(self.analysis)
        self.assertIn("# 文脈補正済みの原型", markdown)
        self.assertIn("# AIによる展開", markdown)
        self.assertIn("# 次に進める道", markdown)

    def test_discord_summary_identifies_archive(self):
        summary = discord_summary("MS-TEST", self.analysis, False)
        self.assertIn("MS-TEST", summary)
        self.assertIn("原音声と生の文字起こしは、そのまま別保存", summary)

    def test_prompt_context_marks_current_utterance(self):
        payload = build_thought_input([("UT-1", "原文")], "UT-1")
        self.assertIn('"current_utterance": "UT-1"', payload)
        self.assertIn("原文", payload)


if __name__ == "__main__":
    unittest.main()
