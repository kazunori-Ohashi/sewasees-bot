from tdd_bot import build_prompt


def test_build_prep_prompt_contains_source_and_structure():
    prompt = build_prompt("サンプルテキスト", "prep")

    assert "サンプルテキスト" in prompt
    assert "POINT" in prompt
    assert "REASON" in prompt
    assert "EXAMPLE" in prompt


def test_build_pas_prompt_contains_source_and_structure():
    prompt = build_prompt("解決したい問題", "pas")

    assert "解決したい問題" in prompt
    assert "PROBLEM" in prompt
    assert "AGITATION" in prompt
    assert "SOLUTION" in prompt
