import json
import unittest

from mind_engine_v2 import (
    THOUGHT_SYSTEM_PROMPT,
    build_thought_input,
    discord_summary,
    parse_thought_analysis,
)


class MindEngineV2RegressionTests(unittest.TestCase):
    def setUp(self):
        self.analysis = {
            "faithful_rendering": "カーネマンのマインドショットガンは、知識と睡眠で発想を増やせるのか。",
            "transcription_corrections": [
                "「アネマ」は文脈上「カーネマン」の認識誤りと判断"
            ],
            "core": "知識の入力と睡眠中の再編成を創造性へ利用できるという仮説。",
            "developed_thought": "知識量は弾数、知識の異質さは散布範囲、睡眠は遠い記憶同士の結合可能性を組み替える時間と考えられる。AIの役割は、着弾点を後から地図にすることになる。",
            "knowledge_connections": [
                "カーネマンの mental shotgun",
                "記憶固定と創造的インキュベーション",
            ],
            "productive_tensions": [
                "知識量だけでなく、異質さや感情的な引っ掛かりが効く可能性がある"
            ],
            "next_paths": [
                "就寝前の入力と翌朝の着想を対で記録する",
                "知識の量と異質さを分けて比較する",
            ],
            "connection_to_prior": "利用者独自の創造性への拡張。",
            "question": "翌朝の着想に、前夜にはなかった接続が生まれていたか？",
        }

    def test_project_context_defines_the_term_and_asr_correction_policy(self):
        self.assertIn("ダニエル・カーネマン", THOUGHT_SYSTEM_PROMPT)
        self.assertIn("元の概念", THOUGHT_SYSTEM_PROMPT)
        self.assertIn("アネマ", THOUGHT_SYSTEM_PROMPT)
        self.assertIn("既に分かる用語の聞き返し", THOUGHT_SYSTEM_PROMPT)

    def test_raw_transcript_is_explicitly_marked_as_raw(self):
        payload = json.loads(build_thought_input([("UT-1", "アネマのマインドショットガン")], "UT-1"))
        self.assertEqual(payload["conversation"][0]["raw_transcript"], "アネマのマインドショットガン")

    def test_response_keeps_correction_and_development_separate(self):
        parsed = parse_thought_analysis(json.dumps(self.analysis, ensure_ascii=False))
        summary = discord_summary("MS-TEST", parsed, False)
        self.assertIn("音声認識の補正", summary)
        self.assertIn("AIが一段先へ進めると", summary)
        self.assertIn("カーネマン", summary)
        self.assertLessEqual(len(summary), 1990)


if __name__ == "__main__":
    unittest.main()
