"""Unit tests for sentence splitting and AI phrase span extraction."""

from app.highlighter import (
    MAX_SENTENCES,
    find_ai_phrase_spans,
    split_sentences_with_offsets,
)


def test_split_preserves_abbreviations_decimals_and_exact_offsets():
    text = (
        "Dr. Smith tested v3.14 in the U.S. lab, e.g. on raw logs. "
        "It worked!\n\n"
        "Yes.\n"
        "Here is a longer second paragraph with clear human details."
    )
    sents = split_sentences_with_offsets(text)
    assert len(sents) == 4

    # Exact slice matches original substrings without corrupting abbreviations or decimals.
    assert text[sents[0]["start"] : sents[0]["end"]] == (
        "Dr. Smith tested v3.14 in the U.S. lab, e.g. on raw logs."
    )
    assert text[sents[1]["start"] : sents[1]["end"]] == "It worked!"
    assert sents[1]["too_short"] is True
    assert sents[2]["too_short"] is True
    assert sents[0]["paragraph"] == sents[1]["paragraph"]
    assert sents[3]["paragraph"] > sents[0]["paragraph"]
    assert sents[3]["too_short"] is False


def test_split_caps_very_long_text_without_losing_tail():
    paras = [
        " ".join(f"Sentence number {i} has several ordinary words here." for i in range(6))
        for _ in range(20)
    ]
    text = "\n\n".join(paras)
    sents = split_sentences_with_offsets(text)
    assert len(sents) <= MAX_SENTENCES
    # Coverage reaches all the way to the end of the original text.
    assert sents[0]["start"] == 0
    assert sents[-1]["end"] == len(text)


def test_find_ai_phrase_spans_non_overlapping_and_covers_openers_markers():
    text = (
        "In today's digital age, it is crucial to delve into the intricate landscape. "
        "In conclusion, clear writing matters."
    )
    spans = find_ai_phrase_spans(text)
    assert spans
    categories = {s["category"] for s in spans}
    assert "opener" in categories
    assert "marker" in categories
    assert "closer" in categories

    # Strictly sorted and non-overlapping.
    for prev, curr in zip(spans, spans[1:], strict=False):
        assert prev["end"] <= curr["start"]
        assert text[curr["start"] : curr["end"]] == curr["text"]


def test_find_vietnamese_ai_phrase_spans():
    text = (
        "Trong kỷ nguyên số, công nghệ không chỉ thay đổi cách làm việc mà còn đóng vai trò then chốt "
        "trong giáo dục. Tóm lại, cần lưu ý rằng chất lượng nội dung mới là yếu tố quyết định."
    )
    spans = find_ai_phrase_spans(text)
    assert spans
    categories = {s["category"] for s in spans}
    assert "opener" in categories
    assert "marker" in categories
    assert "closer" in categories
    assert "filler" in categories
    for prev, curr in zip(spans, spans[1:], strict=False):
        assert prev["end"] <= curr["start"]
        assert text[curr["start"] : curr["end"]] == curr["text"]
