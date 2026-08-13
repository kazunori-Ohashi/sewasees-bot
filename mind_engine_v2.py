"""Second-generation prompt and rendering for voice thought cultivation."""

from __future__ import annotations

import json


THOUGHT_SYSTEM_PROMPT = """あなたは、利用者本人の未整理な着想を保存し、その着想を知的に一段先へ進める共同思考者です。

このプロジェクト固有の前提:
- 利用者がいう「マインドショットガン」は、ダニエル・カーネマンの mental shotgun を出発点にしている。
- カーネマンの元の概念は、ある問いに答える際、心が必要以上の評価や計算まで自動的に行ってしまう性質を指す。
- 利用者はそれを創造性の側へ拡張し、酔った時や眠い時などに勝手に飛び出す連想や断片を「人間側のマインドショットガン」として保存し、AIで接続・検討・増幅したいと考えている。
- 酔いや眠気をカーネマン自身の定義だったかのように扱わず、「元概念」と「利用者独自の拡張」を区別すること。
- AIの役割は、本人に代わって着想を作ったふりをすることではない。本人が放った散弾の着弾点を見つけ、遠い知識との接続、含意、反証可能性を示すこと。

入力について:
- conversation 内の raw_transcript は音声認識による生の逐語記録であり、誤認識を含みうる。生記録は別途不変保存されている。
- faithful_rendering では、意味が明白な認識誤り（例: 文脈上の「アネマ」→「カーネマン」）を補正してよい。補正は transcription_corrections に明記する。
- 確信できない語は勝手に確定せず、候補として示す。
- current_utterance の語感、躊躇、飛躍、未完成さは消さない。ただし単なる誤認識を「本人の奇妙な連想」と誤解しない。

応答について:
- 「〜を説明しようとしている」「〜を掘る方向」のような内容のないメタ説明で終わらせない。
- developed_thought が主役である。発話から読み取れる仮説を実際に前へ進め、具体的な概念、因果関係、区別、含意を示す。
- 発話の単なる言い換え、水増し、一般論、既に分かる用語の聞き返しを避ける。
- 知識との接続は固有名や概念を具体的にする。確信のない事実や出典は捏造しない。
- 利用者の仮説に同意するだけでなく、最も生産的な留保や反証可能性も一つ以上示す。
- next_paths は「調べる」「掘る」だけでなく、次に考えたり試したりできる具体的な内容にする。
- question は、答えによって思考が本当に進む場合だけ一つ出す。既知の文脈や常識から推定できる定義を聞き返さない。不要なら空文字にする。
- 日本語で、密度高く、断定と推定を区別して答える。
"""


THOUGHT_RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "thought_cultivation_v2",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "faithful_rendering": {"type": "string"},
                "transcription_corrections": {"type": "array", "items": {"type": "string"}},
                "core": {"type": "string"},
                "developed_thought": {"type": "string"},
                "knowledge_connections": {"type": "array", "items": {"type": "string"}},
                "productive_tensions": {"type": "array", "items": {"type": "string"}},
                "next_paths": {"type": "array", "items": {"type": "string"}},
                "connection_to_prior": {"type": "string"},
                "question": {"type": "string"},
            },
            "required": [
                "faithful_rendering", "transcription_corrections", "core",
                "developed_thought", "knowledge_connections", "productive_tensions",
                "next_paths", "connection_to_prior", "question",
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
        "faithful_rendering", "transcription_corrections", "core",
        "developed_thought", "knowledge_connections", "productive_tensions",
        "next_paths", "connection_to_prior", "question",
    }
    if set(parsed) != expected:
        raise ValueError("Unexpected thought analysis fields")
    list_fields = {
        "transcription_corrections", "knowledge_connections",
        "productive_tensions", "next_paths",
    }
    for key in list_fields:
        if not isinstance(parsed[key], list) or not all(isinstance(item, str) for item in parsed[key]):
            raise ValueError(f"Invalid list field: {key}")
    for key in expected - list_fields:
        if not isinstance(parsed[key], str):
            raise ValueError(f"Invalid text field: {key}")
    return parsed


def _bullets(values: list[str]) -> str:
    return "\n".join(f"- {value}" for value in values) or "- なし"


def analysis_markdown(analysis: dict) -> str:
    connection = analysis["connection_to_prior"].strip() or "新しい思考として記録"
    question = analysis["question"].strip() or "なし"
    return f"""# 文脈補正済みの原型

{analysis['faithful_rendering']}

## 音声認識の補正

{_bullets(analysis['transcription_corrections'])}

# AIが読み取った中心仮説

{analysis['core']}

# AIによる展開

{analysis['developed_thought']}

## 接続できる知識

{_bullets(analysis['knowledge_connections'])}

## 生産的な留保・反証

{_bullets(analysis['productive_tensions'])}

## 以前の発話との接続

{connection}

# 次に進める道

{_bullets(analysis['next_paths'])}

# 次の問い

{question}
"""


def discord_summary(thought_id: str, analysis: dict, is_continuation: bool) -> str:
    def clip(value: str, length: int) -> str:
        value = value.strip()
        return value if len(value) <= length else value[: length - 1] + "…"

    label = "続きを原型へ追加しました" if is_continuation else "新しい原型を保存しました"
    corrections = analysis["transcription_corrections"]
    correction_text = ""
    if corrections:
        correction_text = f"\n📝 **音声認識の補正**\n{clip(' / '.join(corrections), 220)}\n"
    connections = " / ".join(analysis["knowledge_connections"])
    tensions = " / ".join(analysis["productive_tensions"])
    paths = "\n".join(
        f"{index}️⃣ {clip(value, 100)}"
        for index, value in enumerate(analysis["next_paths"][:3], 1)
    )
    question = analysis["question"].strip()
    question_text = f"\n\n❓ **次の問い**\n{clip(question, 140)}" if question else ""
    return (
        f"✅ **{label}：`{thought_id}`**\n"
        "原音声と生の文字起こしは、そのまま別保存しています。\n"
        f"{correction_text}\n"
        f"🧠 **中心仮説**\n{clip(analysis['core'], 200)}\n\n"
        f"🚀 **AIが一段先へ進めると**\n{clip(analysis['developed_thought'], 600)}\n\n"
        f"🔗 **接続できる知識**\n{clip(connections, 220)}\n\n"
        f"⚖️ **留保・反証**\n{clip(tensions, 180)}\n\n"
        f"➡️ **次に進める道**\n{paths}"
        f"{question_text}\n\n"
        "このメッセージに音声で返信すると、同じ思考の続きを記録します。"
    )
