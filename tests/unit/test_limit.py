import pytest

import tdd_bot


def test_limit_increment(monkeypatch):
    monkeypatch.setenv("DAILY_RATE_LIMIT", "5")
    monkeypatch.setattr(tdd_bot, "RATE_LIMIT_CACHE", {})

    for _ in range(5):
        assert tdd_bot.limit_user("123") is True


def test_limit_exceeded(monkeypatch):
    monkeypatch.setenv("DAILY_RATE_LIMIT", "5")
    monkeypatch.setattr(tdd_bot, "RATE_LIMIT_CACHE", {})

    for _ in range(5):
        tdd_bot.limit_user("999")

    with pytest.raises(tdd_bot.UsageLimitExceeded):
        tdd_bot.limit_user("999")
