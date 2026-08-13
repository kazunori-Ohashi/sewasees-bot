"""Compare models on the same raw thought without the production JSON form."""

from __future__ import annotations

import asyncio
import os
import time

from dotenv import load_dotenv
from openai import AsyncOpenAI


TRANSCRIPT = (
    "アテンションエコノミーについて、いろいろ語り合わなければいけない。"
    "アテンションエコノミーわかってる?人の注意を引いたときにどう処理するかって話だよ。"
    "整理整頓してみて。"
)

SYSTEM_PROMPT = """あなたは、利用者の音声メモを材料に実際に考える知的な共同研究者です。
単なる要約、言い換え、相槌、分類項目の穴埋めはしないでください。
入力に既存の学術・社会概念があれば、その標準的な意味をまず正確に踏まえ、利用者独自の理解や拡張と区別してください。
発話が曖昧なら、もっとも有力な複数の読みを自分で分けて考えてください。
発話から重要な区別、機序、帰結、反証のうち本当に有用なものを選び、まとまりのある日本語本文として答えてください。
発話にない前提を勝手に事実化せず、推定は推定と明記してください。
用語を英語ラベルへ置換しただけの「コード化」や、内容のない質問で終えることは禁止します。
600〜1000字を目安に、密度を優先してください。見出しや箇条書きは必要な場合だけ使ってください。
"""


CASES = [
    ("A", "gpt-5.4-mini", "low"),
    ("B", "gpt-5.4-mini", "medium"),
    ("C", "gpt-5.4", "medium"),
    ("D", "gpt-4.1-mini", None),
    ("E", "gpt-4o-mini", None),
]


async def run_case(client: AsyncOpenAI, label: str, model: str, effort: str | None):
    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"音声認識された発話:\n{TRANSCRIPT}"},
        ],
        "max_completion_tokens": 2400,
        "timeout": 120,
    }
    if effort is not None:
        kwargs["reasoning_effort"] = effort
    started = time.monotonic()
    try:
        response = await client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        usage = response.usage
        details = getattr(usage, "completion_tokens_details", None)
        reasoning_tokens = getattr(details, "reasoning_tokens", None)
        return {
            "label": label,
            "requested_model": model,
            "actual_model": response.model,
            "effort": effort or "n/a",
            "seconds": round(time.monotonic() - started, 2),
            "finish_reason": choice.finish_reason,
            "reasoning_tokens": reasoning_tokens,
            "content": choice.message.content or "",
            "error": "",
        }
    except Exception as exc:
        return {
            "label": label,
            "requested_model": model,
            "actual_model": "",
            "effort": effort or "n/a",
            "seconds": round(time.monotonic() - started, 2),
            "finish_reason": "",
            "reasoning_tokens": None,
            "content": "",
            "error": f"{type(exc).__name__}: {str(exc)[:300]}",
        }


async def main() -> None:
    load_dotenv()
    client = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
    results = await asyncio.gather(
        *(run_case(client, label, model, effort) for label, model, effort in CASES)
    )
    for result in results:
        print(f"===== CANDIDATE {result['label']} =====")
        print(
            " | ".join(
                [
                    f"requested={result['requested_model']}",
                    f"actual={result['actual_model'] or '-'}",
                    f"effort={result['effort']}",
                    f"seconds={result['seconds']}",
                    f"finish={result['finish_reason'] or '-'}",
                    f"reasoning_tokens={result['reasoning_tokens']}",
                ]
            )
        )
        print(result["error"] or result["content"])
        print()


if __name__ == "__main__":
    asyncio.run(main())
