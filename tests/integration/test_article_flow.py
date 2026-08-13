from types import SimpleNamespace

import pytest

from tdd_bot import TDDBot


class FakeCompletions:
    def __init__(self):
        self.request = None

    async def create(self, **kwargs):
        self.request = kwargs
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="# 生成記事\n本文"))]
        )


@pytest.mark.asyncio
async def test_generate_article_uses_current_prompt_and_returns_markdown():
    completions = FakeCompletions()
    bot = object.__new__(TDDBot)
    bot.openai_client = SimpleNamespace(
        chat=SimpleNamespace(completions=completions)
    )

    result = await bot.generate_article("入力資料", style="prep")

    assert result == "# 生成記事\n本文"
    assert completions.request["model"]
    assert "入力資料" in completions.request["messages"][1]["content"]
    assert "POINT" in completions.request["messages"][1]["content"]
