import json
from types import SimpleNamespace


class FakeTwoStageCompletions:
    def __init__(self):
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if len(self.calls) % 2 == 1:
            content = (
                "未完成な着想を即時に残す価値は、結論ではなく連想が生まれた時点の経路を保存できることにある。"
                "完成後の文章だけを残すと、どの語からどの概念へ飛んだかという創造性の材料が消える。"
                "一方で断片だけでは後から意味を復元できないため、原型と解釈を分離して併存させる必要がある。さらに、AIの解釈を原型へ混ぜず別の派生物にすれば、後から異なる仮説で読み直せる。保存対象は完成した意味だけではなく、意味が生まれる前の分岐可能性そのものになる。"
            )
            model = "gpt-5.4-test"
        else:
            payload = {
                "faithful_rendering": "眠い時に浮かんだ、まだ形になっていない考え。",
                "transcription_corrections": [],
                "record_type": "hypothesis",
                "title": "未完成な着想の保存",
                "thesis": "未完成な着想は連想経路を保存する。",
                "distinctions": ["完成度と発生時の情報量"],
                "causal_or_logical_model": ["即時記録→連想経路の保存"],
                "derived_implications": ["整形前の断片も検索対象にする"],
                "counterpoints": ["断片だけでは後から意味を復元できない場合がある"],
                "codes": {
                    "concepts": ["発散的思考"],
                    "variables": ["完成度"],
                    "relations": ["即時記録→保存"],
                    "tags": ["記憶"],
                },
                "connection_to_prior": "",
                "next_probe": "",
            }
            content = json.dumps(payload, ensure_ascii=False)
            model = "gpt-5.4-mini-test"
        return SimpleNamespace(
            model=model,
            usage=SimpleNamespace(
                completion_tokens_details=SimpleNamespace(reasoning_tokens=100)
            ),
            choices=[
                SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(content=content),
                )
            ],
        )
