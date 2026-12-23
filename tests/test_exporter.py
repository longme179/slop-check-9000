"""Unit tests for standalone highlighted HTML report export."""

from app.exporter import render_html_export
from app.schemas import AnalysisReport, EngineResult, Verdict


def _sample_report(text: str) -> AnalysisReport:
    return AnalysisReport(
        id="abc123def456",
        source_type="text",
        source=text[:80],
        text_excerpt=text,
        word_count=len(text.split()),
        engine_results=[
            EngineResult(
                engine_name="Voi UltraBERT-380M",
                score=0.92,
                verdict=Verdict.SLOP,
                details="AI-edit fraction: 92.0%",
                description="UltraBERT-380M regressor",
            ),
            EngineResult(
                engine_name="Structural Analysis",
                score=0.18,
                verdict=Verdict.CLEAN,
                details="No structural anomalies",
                description="Structural metrics",
            ),
        ],
        overall_score=84.5,
        overall_verdict="Slop detected",
        engines_flagged=1,
        engines_total=2,
        language_override="en",
    )


def test_html_export_preserves_colors_keywords_coach_and_escapes_xss():
    text = (
        "In today's digital age, teams delve into <script>alert(1)</script> workflows. "
        "Clear benchmarks matter."
    )
    report = _sample_report(text)
    s1_end = text.index("Clear") - 1
    delve_start = text.index("delve")
    highlight = {
        "language": "en",
        "sentences": [
            {
                "index": 0,
                "start": 0,
                "end": s1_end,
                "word_count": 10,
                "too_short": False,
                "score": 88.2,
                "band": "slop",
                "signals": {"gradient": 90.0, "voi": 92.0},
                "markers": [
                    {
                        "start": delve_start,
                        "end": delve_start + 5,
                        "text": "delve",
                        "category": "marker",
                        "severity": "high",
                        "reason": "Từ khóa AI kinh điển",
                        "suggestions": ["explore", "look into"],
                    }
                ],
            },
            {
                "index": 1,
                "start": s1_end + 1,
                "end": len(text),
                "word_count": 3,
                "too_short": True,
                "score": None,
                "band": "clean",
                "signals": {},
                "markers": [],
            },
        ],
        "summary": {
            "total": 2,
            "scored": 1,
            "ai_sentences": 1,
            "suspicious_sentences": 0,
            "flagged_phrases": 1,
        },
        "coaching": {
            "status": "action_needed",
            "priority_sentences": [
                {
                    "index": 0,
                    "score": 88.2,
                    "band": "slop",
                    "preview": text[:s1_end],
                    "reason": "dính 1 cụm/từ khóa AI",
                }
            ],
            "tips": [
                {
                    "id": "replace_ai_keywords",
                    "priority": "high",
                    "title": "Xử lý 1 từ khóa AI",
                    "detail": "Thay delve bằng explore.",
                }
            ],
        },
    }

    out = render_html_export(report, highlight)
    assert out.startswith("<!DOCTYPE html>")
    # Exact engine colors and print preservation present
    assert "#FEF08A" in out and "#FDBA74" in out and "#FCA5A5" in out and "#FACC00" in out
    assert "print-color-adjust:exact" in out
    # Highlighted sentence + keyword mark + coach + engine table
    assert 'class="sent s-slop"' in out
    assert '<mark class="pm" data-sev="high"' in out
    assert "Hướng dẫn giảm tỉ lệ % AI" in out
    assert "Voi UltraBERT-380M" in out
    assert "Chế độ: EN (thủ công)" in out
    # XSS payloads escaped in both HTML body and embedded JSON script tag
    assert "<script>alert(1)</script>" not in out
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in out

    from app.exporter import _safe_json_for_script

    assert "</script>" not in _safe_json_for_script({"x": "</script><img onerror=1>"})
    assert "<\\/script>" in _safe_json_for_script({"x": "</script>"})
