"""Unit tests for AI keyword flagging, replacement suggestions, and writing coach."""

from app.engines.linguistic import LinguisticEngine
from app.highlighter import find_ai_phrase_spans, split_sentences_with_offsets
from app.writing_coach import build_writing_coach


def test_flagged_spans_include_suggestions_and_structural_flags():
    text = (
        "In today's digital age, teams delve into meticulous workflows—often quickly—without friction. "
        "Reliability: Every check must stay reproducible. Latency: Local cache keeps startup fast. "
        "In conclusion, clear writing matters."
    )
    spans = find_ai_phrase_spans(text, include_structural=True)
    cats = {s["category"] for s in spans}
    assert {"opener", "marker", "closer", "em_dash", "colon_def"}.issubset(cats)

    # Every span carries severity, Vietnamese reason, and suggestions list.
    for sp in spans:
        assert sp["severity"] in ("high", "medium", "low")
        assert sp["reason"]
        assert isinstance(sp["suggestions"], list)

    delve = next(s for s in spans if s["text"].lower() == "delve")
    assert "explore" in delve["suggestions"]


def test_vietnamese_extra_flags_and_suggestions_keep_linguistic_engine_unchanged():
    text = (
        "Trong bối cảnh hiện nay, bài nghiên cứu đóng vai trò then chốt và có thể thấy rằng "
        "cách làm này mang lại nhiều lợi ích một cách toàn diện, từ đó góp phần nâng cao chất lượng."
    )
    spans = find_ai_phrase_spans(text)
    found_lower = {s["text"].lower() for s in spans}
    assert "trong bối cảnh hiện nay" in found_lower
    assert "đóng vai trò then chốt" in found_lower
    assert "có thể thấy rằng" in found_lower

    # Ensure LinguisticEngine calibration corpus scoring was NOT mutated by extra UI-only phrases.
    only_extra = "Trong bối cảnh hiện nay, có thể thấy rằng việc này mang tính chất tham khảo."
    assert LinguisticEngine().analyze(only_extra).score == 0.0


def test_writing_coach_generates_tailored_tips_for_ai_and_clean_texts():
    ai_text = (
        "In today's digital age, companies delve into robust paradigms to streamline workflows. "
        "Moreover, these holistic solutions foster synergy across every modern stakeholder group. "
        "Furthermore, teams leverage cutting-edge systems to elevate outcomes seamlessly today. "
        "In conclusion, clear priorities unlock the full potential of every growing team."
    )
    sents = split_sentences_with_offsets(ai_text)
    for s in sents:
        s["score"] = 88.0
        s["band"] = "slop"
        s["markers"] = []
    markers = find_ai_phrase_spans(ai_text)
    keywords, coach = build_writing_coach(
        ai_text, "en", sents, markers, overall_score=89.5
    )
    assert keywords
    assert coach["status"] == "action_needed"
    assert len(coach["priority_sentences"]) >= 1
    tip_ids = {t["id"] for t in coach["tips"]}
    assert "rewrite_top_sentences" in tip_ids
    assert "replace_ai_keywords" in tip_ids
    assert "vary_sentence_length" in tip_ids

    # Clean human text with no AI phrases or high scores -> clean status
    clean_text = (
        "I bought the white K380 keyboard last week for 600k because my laptop keys broke. "
        "It feels heavier than expected, and fits easily in my backpack. "
        "One downside: no flip-out feet, so my wrists get tired after an hour."
    )
    c_sents = split_sentences_with_offsets(clean_text)
    for s in c_sents:
        s["score"] = 12.0
        s["band"] = "clean"
        s["markers"] = []
    c_markers = find_ai_phrase_spans(clean_text)
    c_kw, c_coach = build_writing_coach(
        clean_text, "en", c_sents, c_markers, overall_score=14.0
    )
    assert c_kw == []
    assert c_coach["status"] == "clean"


def test_writing_coach_gives_honest_deep_rewrite_tip_when_no_keywords():
    text = (
        "Nghiên cứu khảo sát sinh viên đại học về mức độ hài lòng với phòng học và thư viện. "
        "Số liệu được xử lý bằng phần mềm thống kê để đo tương quan giữa các nhóm tiêu chí. "
        "Kết quả cho thấy yếu tố cơ sở vật chất có tác động lớn nhất tới cảm nhận chung."
    )
    sents = split_sentences_with_offsets(text)
    for s in sents:
        s["score"] = 76.0
        s["band"] = "likely"
        s["markers"] = []
    markers = find_ai_phrase_spans(text)
    _, coach = build_writing_coach(
        text,
        "vi",
        sents,
        markers,
        overall_score=74.0,
        engine_scores={"Modern Binoculars": 0.85},
    )
    tip_ids = {t["id"] for t in coach["tips"]}
    assert "deep_rewrite_needed" in tip_ids
