import json
from types import SimpleNamespace
import unittest

from thought_completion import generate_thought_analysis


def valid_payload():
    return {
        "faithful_rendering": "補正済みの原型",
        "transcription_corrections": [],
        "record_type": "hypothesis",
        "title": "検証用記録",
        "thesis": "中心命題",
        "intellectual_response": "一段先へ進めた思考",
        "distinctions": ["区別"],
        "causal_or_logical_model": ["前提→結果"],
        "derived_implications": ["含意"],
        "counterpoints": ["留保"],
        "codes": {
            "concepts": ["概念"],
            "variables": ["変数"],
            "relations": ["関係"],
            "tags": ["タグ"],
        },
        "connection_to_prior": "",
        "next_probe": "",
    }


class FakeCompletions:
    def __init__(self, contents):
        self.contents = iter(contents)
        self.calls = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        content = next(self.contents)
        return SimpleNamespace(
            model="gpt-5.4-mini-test",
            usage=SimpleNamespace(
                completion_tokens_details=SimpleNamespace(reasoning_tokens=100)
            ),
            choices=[
                SimpleNamespace(
                    finish_reason="length" if not content else "stop",
                    message=SimpleNamespace(content=content),
                )
            ],
        )


class ThoughtCompletionTests(unittest.IsolatedAsyncioTestCase):
    async def test_valid_first_response_is_used(self):
        completions = FakeCompletions([json.dumps(valid_payload())])
        client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        _, _, analysis = await generate_thought_analysis(
            client,
            model="gpt-5.4-mini",
            context=[("UT-1", "発話")],
            utterance_id="UT-1",
        )
        self.assertEqual(analysis["thesis"], "中心命題")
        self.assertEqual(len(completions.calls), 1)
        self.assertEqual(completions.calls[0]["reasoning_effort"], "low")

    async def test_empty_response_is_retried_with_more_room(self):
        completions = FakeCompletions(["", json.dumps(valid_payload())])
        client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        _, _, analysis = await generate_thought_analysis(
            client,
            model="gpt-5.4-mini",
            context=[("UT-1", "発話")],
            utterance_id="UT-1",
        )
        self.assertEqual(analysis["intellectual_response"], "一段先へ進めた思考")
        self.assertEqual(len(completions.calls), 2)
        self.assertEqual(completions.calls[1]["max_completion_tokens"], 5000)


if __name__ == "__main__":
    unittest.main()
