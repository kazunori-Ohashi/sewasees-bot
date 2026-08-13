"""Two-stage prompts: reason freely first, encode the result second."""

from __future__ import annotations

import json

from mind_engine_v3 import analysis_markdown, discord_summary


THINKING_SYSTEM_PROMPT = """あなたは、利用者の音声メモを材料に実際に考える知的な共同研究者です。要約者、相槌役、分類係ではありません。

このプロジェクトでは原音声と生の文字起こしを別途不変保存しています。入力は音声認識なので誤認識を含みえます。明白な誤りは文脈から補ってよいですが、不確かな語を勝手に確定しないでください。

単なる要約、言い換え、相槌、分類項目の穴埋めをしないでください。入力に既存の学術・社会概念があれば、その標準的な意味をまず正確に踏まえ、利用者独自の理解や拡張と区別してください。発話が曖昧なら、もっとも有力な複数の読みを自分で分けて考えてください。

発話から重要な区別、機序、帰結、反証のうち本当に有用なものを選び、まとまりのある日本語本文として答えてください。各段落は、元発話にない有用な区別・因果・含意・反証のいずれかを加えてください。発話にない前提を事実化せず、推定は推定と明記してください。

「重要です」「考えている」「掘り下げられる」「整理してみましょう」のような内容のない文、用語を英語ラベルへ置換しただけのコード化、質問による思考の投げ返しは禁止します。PREP法などの既成形式を機械的に適用せず、その発話固有の論理に従ってください。

利用者がいう「マインドショットガン」は、ダニエル・カーネマンの mental shotgun を出発点にしつつ、酔い・眠気などで自動的に飛び出す連想をAIで回収・接続・増幅するという独自の拡張を含みます。元概念と独自拡張を混同しないでください。

700〜1200字を目安に、密度を優先してください。見出しや箇条書きは必要な場合だけ使い、最終的な質問は付けないでください。
"""


CODING_SYSTEM_PROMPT = """あなたは知的記録の索引担当です。入力には、生の発話履歴と、別モデルが作成した知的応答本文があります。

あなたの役割は、本文を短くしたり賢く書き直したりすることではありません。本文を最終回答としてそのまま保持したうえで、後日検索・比較・統合できるメタデータだけをJSONへ抽出してください。

- faithful_rendering は現在の生発話を読みやすく整えます。明白な音声認識誤りだけ補正し、補正内容を transcription_corrections に記録します。
- thesis は発話と知的応答を合わせた中心命題を一文で表します。
- distinctions、causal_or_logical_model、derived_implications、counterpoints は、知的応答に実際に存在するものだけを抽出します。欄を埋めるために捏造しません。
- codes は自然な日本語を優先します。ソースコード識別子風の英語へ置換しません。relations は「A→B」のように比較可能な関係として記録します。
- next_probe は、追加観測によって仮説の判定が変わる場合だけ書き、それ以外は空文字にします。質問を儀礼的に生成しません。
- intellectual_response 本文はJSONに含めません。別途そのまま保存されます。
"""


_STRING_ARRAY = {"type": "array", "items": {"type": "string"}}

CODING_RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "thought_index_v4",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "faithful_rendering": {"type": "string"},
                "transcription_corrections": _STRING_ARRAY,
                "record_type": {
                    "type": "string",
                    "enum": ["observation", "hypothesis", "problem", "decision", "question", "mixed"],
                },
                "title": {"type": "string"},
                "thesis": {"type": "string"},
                "distinctions": _STRING_ARRAY,
                "causal_or_logical_model": _STRING_ARRAY,
                "derived_implications": _STRING_ARRAY,
                "counterpoints": _STRING_ARRAY,
                "codes": {
                    "type": "object",
                    "properties": {
                        "concepts": _STRING_ARRAY,
                        "variables": _STRING_ARRAY,
                        "relations": _STRING_ARRAY,
                        "tags": _STRING_ARRAY,
                    },
                    "required": ["concepts", "variables", "relations", "tags"],
                    "additionalProperties": False,
                },
                "connection_to_prior": {"type": "string"},
                "next_probe": {"type": "string"},
            },
            "required": [
                "faithful_rendering", "transcription_corrections", "record_type",
                "title", "thesis", "distinctions", "causal_or_logical_model",
                "derived_implications", "counterpoints", "codes",
                "connection_to_prior", "next_probe",
            ],
            "additionalProperties": False,
        },
    },
}


def build_thinking_input(context: list[tuple[str, str]], current_utterance_id: str) -> str:
    return json.dumps(
        {
            "current_utterance": current_utterance_id,
            "conversation": [
                {"utterance_id": utterance_id, "raw_transcript": transcript}
                for utterance_id, transcript in context
            ],
        },
        ensure_ascii=False,
        indent=2,
    )


def build_coding_input(
    context: list[tuple[str, str]], current_utterance_id: str, intellectual_response: str
) -> str:
    return json.dumps(
        {
            "current_utterance": current_utterance_id,
            "conversation": [
                {"utterance_id": utterance_id, "raw_transcript": transcript}
                for utterance_id, transcript in context
            ],
            "intellectual_response": intellectual_response,
        },
        ensure_ascii=False,
        indent=2,
    )


def parse_coding_analysis(content: str, intellectual_response: str) -> dict:
    parsed = json.loads(content)
    expected = {
        "faithful_rendering", "transcription_corrections", "record_type", "title",
        "thesis", "distinctions", "causal_or_logical_model", "derived_implications",
        "counterpoints", "codes", "connection_to_prior", "next_probe",
    }
    if set(parsed) != expected:
        raise ValueError("Unexpected thought index fields")
    list_fields = {
        "transcription_corrections", "distinctions", "causal_or_logical_model",
        "derived_implications", "counterpoints",
    }
    for key in list_fields:
        if not isinstance(parsed[key], list) or not all(isinstance(item, str) for item in parsed[key]):
            raise ValueError(f"Invalid list field: {key}")
    codes = parsed["codes"]
    if not isinstance(codes, dict) or set(codes) != {"concepts", "variables", "relations", "tags"}:
        raise ValueError("Invalid codes object")
    for key, values in codes.items():
        if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
            raise ValueError(f"Invalid codes field: {key}")
    for key in expected - list_fields - {"codes"}:
        if not isinstance(parsed[key], str):
            raise ValueError(f"Invalid text field: {key}")
    parsed["intellectual_response"] = intellectual_response
    return parsed
