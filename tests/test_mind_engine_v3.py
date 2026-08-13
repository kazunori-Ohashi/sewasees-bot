import json
import unittest

from mind_engine_v3 import (
    THOUGHT_SYSTEM_PROMPT,
    analysis_markdown,
    build_thought_input,
    discord_summary,
    parse_thought_analysis,
)


def sleep_payload():
    return {
        "faithful_rendering": "睡眠について考える必要がある。ちゃんと寝られるか、睡眠を継続できるか。この二つはとても大事だ。",
        "transcription_corrections": ["『能やったら』は文脈上の誤認識として除外"],
        "record_type": "problem",
        "title": "睡眠を開始・維持・回復に分けて扱う",
        "thesis": "睡眠の問題は、入眠可能性と睡眠維持可能性を別々に測らなければ原因も対策も混同する。",
        "intellectual_response": "この発話が切り分けているのは睡眠時間ではなく、睡眠の開始可能性と維持可能性である。両者は同じ『眠れない』に見えても、前者は就床前の覚醒やリズム、後者は中途覚醒を生む環境・身体条件が主な説明変数になり、介入も異なる。さらに翌日の回復感を結果変数として加えると、長く眠ったかではなく、開始・維持・回復のどこが壊れているかを比較できる。",
        "distinctions": ["入眠可能性と睡眠維持可能性", "睡眠時間と翌日の回復度"],
        "causal_or_logical_model": ["就床前覚醒→入眠潜時", "中途覚醒要因→睡眠維持", "開始と維持→翌日の回復度"],
        "derived_implications": ["単一の睡眠時間では改善点を特定できない", "三変数を別々に記録すれば対策の効果を比較できる"],
        "counterpoints": ["主観的回復度は睡眠以外の体調にも左右される"],
        "codes": {
            "concepts": ["入眠", "睡眠維持", "回復度"],
            "variables": ["入眠潜時", "中途覚醒回数", "翌朝回復度"],
            "relations": ["開始×維持→回復"],
            "tags": ["睡眠", "自己観察", "健康"],
        },
        "connection_to_prior": "睡眠を発想の再編成に利用する議論の前提条件。",
        "next_probe": "問題が起きるのは、寝つくまで・夜中・翌朝のどこか。",
    }


class MindEngineV3Tests(unittest.TestCase):
    def test_prompt_forbids_paraphrase_and_requires_reasoning(self):
        self.assertIn("言い換えではなく", THOUGHT_SYSTEM_PROMPT)
        self.assertIn("暗黙に分けられている概念や変数", THOUGHT_SYSTEM_PROMPT)
        self.assertIn("反証条件", THOUGHT_SYSTEM_PROMPT)
        self.assertIn("コード化", THOUGHT_SYSTEM_PROMPT)
        self.assertIn("睡眠は大事", THOUGHT_SYSTEM_PROMPT)

    def test_structured_record_is_parseable_and_searchable(self):
        analysis = parse_thought_analysis(json.dumps(sleep_payload(), ensure_ascii=False))
        self.assertEqual(analysis["record_type"], "problem")
        self.assertIn("入眠潜時", analysis["codes"]["variables"])
        self.assertIn("開始×維持→回復", analysis["codes"]["relations"])

    def test_discord_response_leads_with_substantive_answer(self):
        summary = discord_summary("MS-SLEEP", sleep_payload(), False)
        self.assertIn("🧠 **応答**", summary)
        self.assertIn("開始可能性と維持可能性", summary)
        self.assertIn("再利用コード", summary)
        self.assertNotIn("発展方向", summary)
        self.assertLessEqual(len(summary), 1990)

    def test_archive_keeps_reasoning_and_codes(self):
        markdown = analysis_markdown(sleep_payload())
        self.assertIn("## 知的応答", markdown)
        self.assertIn("## 因果・論理モデル", markdown)
        self.assertIn("## 再利用コード", markdown)

    def test_raw_input_is_still_marked_as_raw(self):
        value = build_thought_input([("UT-1", "能やったら")], "UT-1")
        self.assertIn('"raw_transcript": "能やったら"', value)


if __name__ == "__main__":
    unittest.main()
