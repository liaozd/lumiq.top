import pytest

from lumiq_api.content.tokenize import tokenize


def test_parity_with_typescript(tokenize_fixture):
    """Python 侧的切分必须与 apps/web 的 TS 实现逐字一致。"""
    wrong = [
        (item["text"], tokenize(item["text"]), item["tokens"])
        for item in tokenize_fixture
        if tokenize(item["text"]) != item["tokens"]
    ]
    assert wrong == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("知识库", ["知识", "识库"]),
        ("猫", ["猫"]),
        ("Hello, World 2026!", ["hello", "world", "2026"]),
        ("", []),
    ],
)
def test_basic(text, expected):
    assert tokenize(text) == expected
