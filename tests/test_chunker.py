import re
import pytest
from audiobook.chunker import split_text


@pytest.mark.parametrize("target", [40, 90, 150])
def test_complete_sentences_and_order(target):
    sentences = [" ".join(f"word{i}_{j}" for j in range(14)) + "." for i in range(30)]
    text = "\n\n".join(sentences)
    chunks = split_text(text, target)
    assert " ".join(chunks).split() == text.split()
    assert all(len(c.split()) <= target + 10 for c in chunks)
    assert all(c.endswith(".") for c in chunks)


def test_long_sentence_prefers_clause_and_never_loses_text():
    text = " ".join(["first"] * 75) + "; " + " ".join(["second"] * 130) + "."
    chunks = split_text(text)
    assert chunks[0].endswith(";")
    assert max(len(c.split()) for c in chunks) <= 100
    assert " ".join(chunks).split() == text.split()


def test_short_and_non_latin_text():
    assert split_text("A short story.") == ["A short story."]
    text = "你好世界。新的故事开始了！"
    assert re.sub(r"\s", "", "".join(split_text(text))) == text


@pytest.mark.parametrize("target", [39, 151])
def test_invalid_settings(target):
    with pytest.raises(ValueError):
        split_text("A story.", target)
