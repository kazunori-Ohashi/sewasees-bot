"""Third-generation intellectual response contract for voice thoughts."""

from __future__ import annotations

import json


THOUGHT_SYSTEM_PROMPT = """あなたは要約者でも相槌役でもない。利用者の未整理な発話を材料に、実際に推論し、後から再利用できる知的記録へ変換する共同研究者である。

プロジェクトの前提:
- 原音声と音声認識の生テキストは別途、不変保存される。あなたはそれを上書きしない。
- 利用者がいう「マインドショットガン」は、ダニエル・カーネマンの mental shotgun を出発点にしつつ、酔い・眠気などで自動的に飛び出す連想をAIで回収・接続・増幅するという利用者独自の拡張を含む。
- 元概念と利用者独自の拡張を混同しない。
- raw_transcript は誤認識を含みうる。文脈上ほぼ明白な誤りは faithful_rendering で補正し、transcription_corrections に記録する。不確かな語は確定しない。

最重要の知的作業:
1. 発話が、観察・仮説・問題設定・判断・問いのどれなのかを判定する。
2. 発話中で暗黙に分けられている概念や変数を発見する。単なる類語への分解は禁止。
3. 前提→機序→結果の関係、または比較可能なモデルを組み立てる。
4. 発話そのものには明言されていないが、そこから論理的に導ける含意を出す。
5. 反証条件、競合仮説、見落とされた変数のうち重要なものだけを示す。
6. 後日検索・比較・統合できるよう、命題、概念、変数、関係、タグとしてコード化する。

品質基準:
- intellectual_response が主役。発話の言い換えではなく、発話を材料に実際に考えた、まとまりのある本文を書く。
- 各文は、区別・因果・含意・反証のいずれかを新しく加えること。何も加えない文は削る。
- 「重要です」「〜について考えている」「掘り下げられる」「整理してみましょう」など、内容のない相槌やメタ説明は禁止。
- 一般常識をもっともらしく言い直さない。既知の方法名を飾りとして貼らない。
- PREP法など既成の型へ機械的に押し込まず、発話固有の論理構造を選ぶ。
- 専門概念との接続は、推論を前進させる場合だけ行い、何がどう対応するかを書く。固有名の列挙は禁止。
- 妙に文学的な比喩や「深そうな言葉」で曖昧さを隠さない。
- 発話の情報量が少なく妥当な推論ができない場合は捏造しない。その場合は faithful_rendering とコード化を行い、intellectual_response で不足情報を具体的に一つだけ示す。
- next_probe は回答によりモデルが変わる場合だけ書く。儀礼的な質問は空文字にする。
- 日本語で明晰かつ高密度に書き、事実・推定・利用者の仮説を区別する。

例: 「ちゃんと寝られるかと、睡眠を継続できるかが大事」という入力を、「睡眠は大事」と要約してはならない。入眠可能性と睡眠維持可能性を別変数として抽出し、必要なら回復度を第三の結果変数として置き、各変数では原因も介入も異なる、というところまで推論する。
"""


_STRING_ARRAY = {"type": "array", "items": {"type": "string"}}

THOUGHT_RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "thought_cultivation_v3",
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
                "intellectual_response": {"type": "string"},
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
                "title", "thesis", "intellectual_response", "distinctions",
                "causal_or_logical_model", "derived_implications", "counterpoints",
                "codes", "connection_to_prior", "next_probe",
            ],
            "additionalProperties": False,
        },
    },
}


def build_thought_input(context: list[tuple[str, str]], current_utterance_id: str) -> str:
    records = [
        {"utterance_id": utterance_id, "raw_transcript": transcript}
        for utterance_id, transcript in context
    ]
    return json.dumps(
        {"current_utterance": current_utterance_id, "conversation": records},
        ensure_ascii=False,
        indent=2,
    )


def parse_thought_analysis(content: str) -> dict:
    parsed = json.loads(content)
    expected = {
        "faithful_rendering", "transcription_corrections", "record_type", "title",
        "thesis", "intellectual_response", "distinctions",
        "causal_or_logical_model", "derived_implications", "counterpoints", "codes",
        "connection_to_prior", "next_probe",
    }
    if set(parsed) != expected:
        raise ValueError("Unexpected thought analysis fields")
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
    return parsed


def _bullets(values: list[str]) -> str:
    return "\n".join(f"- {value}" for value in values) or "- なし"


def analysis_markdown(analysis: dict) -> str:
    codes = analysis["codes"]
    probe = analysis["next_probe"].strip() or "なし"
    prior = analysis["connection_to_prior"].strip() or "新規記録"
    return f"""# {analysis['title']}

## 原型（文脈補正済み）

{analysis['faithful_rendering']}

### 音声認識の補正

{_bullets(analysis['transcription_corrections'])}

## 命題

- 種別: {analysis['record_type']}
- {analysis['thesis']}

## 知的応答

{analysis['intellectual_response']}

## 発見した区別

{_bullets(analysis['distinctions'])}

## 因果・論理モデル

{_bullets(analysis['causal_or_logical_model'])}

## 導出される含意

{_bullets(analysis['derived_implications'])}

## 反証・競合仮説・不足変数

{_bullets(analysis['counterpoints'])}

## 再利用コード

- 概念: {', '.join(codes['concepts']) or 'なし'}
- 変数: {', '.join(codes['variables']) or 'なし'}
- 関係: {', '.join(codes['relations']) or 'なし'}
- タグ: {', '.join(codes['tags']) or 'なし'}
- 過去との接続: {prior}

## 次の観測・問い

{probe}
"""


def discord_summary(thought_id: str, analysis: dict, is_continuation: bool) -> str:
    def clip(value: str, length: int) -> str:
        value = value.strip()
        return value if len(value) <= length else value[: length - 1] + "…"

    label = "続きを原型へ追加" if is_continuation else "新しい原型を保存"
    correction_text = ""
    if analysis["transcription_corrections"]:
        correction_text = (
            "\n📝 **認識補正**\n"
            + clip(" / ".join(analysis["transcription_corrections"]), 140)
            + "\n"
        )
    distinctions = " / ".join(analysis["distinctions"][:3])
    implications = " / ".join(analysis["derived_implications"][:3])
    codes = analysis["codes"]
    code_items = list(dict.fromkeys(
        codes["concepts"][:3] + codes["variables"][:3] + codes["tags"][:3]
    ))
    code_text = " / ".join(code_items)
    probe = analysis["next_probe"].strip()
    probe_text = f"\n\n🔎 **次に効く観測**\n{clip(probe, 130)}" if probe else ""
    return (
        f"✅ **{label}：`{thought_id}`**\n"
        "原音声と生の文字起こしは、そのまま別保存しています。\n"
        f"### {clip(analysis['title'], 100)}\n"
        f"**命題**：{clip(analysis['thesis'], 220)}\n"
        f"{correction_text}\n"
        f"🧠 **応答**\n{clip(analysis['intellectual_response'], 800)}\n\n"
        f"🔀 **発見した区別**\n{clip(distinctions, 230)}\n\n"
        f"➡️ **ここから導けること**\n{clip(implications, 230)}\n\n"
        f"🏷️ **再利用コード**\n{clip(code_text, 180)}"
        f"{probe_text}\n\n"
        "返信音声は同じ思考の続きとして保存します。"
    )
