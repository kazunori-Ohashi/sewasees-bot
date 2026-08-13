import unittest

from tests.fakes_v4 import FakeTwoStageCompletions
from thought_pipeline import generate_thought


class FakeClient:
    def __init__(self):
        completions = FakeTwoStageCompletions()
        self.completions = completions
        self.chat = type("Chat", (), {"completions": completions})()


class ThoughtPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_model_reasons_before_mini_model_indexes(self):
        client = FakeClient()
        result = await generate_thought(
            client,
            reasoning_model="gpt-5.4",
            coding_model="gpt-5.4-mini",
            context=[("UT-1", "未完成な着想を残したい")],
            utterance_id="UT-1",
        )

        self.assertEqual(len(client.completions.calls), 2)
        self.assertEqual(client.completions.calls[0]["model"], "gpt-5.4")
        self.assertEqual(client.completions.calls[0]["reasoning_effort"], "medium")
        self.assertNotIn("response_format", client.completions.calls[0])
        self.assertEqual(client.completions.calls[1]["model"], "gpt-5.4-mini")
        self.assertIn("response_format", client.completions.calls[1])
        self.assertEqual(
            result.analysis["intellectual_response"], result.intellectual_response
        )
        self.assertNotIn("intellectual_response", result.raw_coding)


if __name__ == "__main__":
    unittest.main()
