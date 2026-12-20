"""The regex/statistics engines need no model weights, so they can be pinned down exactly."""

import pytest

from app.engines.formulaic import FormulaicEngine
from app.engines.linguistic import LinguisticEngine
from app.engines.structural import StructuralEngine
from tests.samples import AI_TEXT, HUMAN_TEXT

ENGINES = [
    LinguisticEngine,
    FormulaicEngine,
    StructuralEngine,
]


@pytest.mark.parametrize("engine_cls", ENGINES)
@pytest.mark.parametrize("text", [AI_TEXT, HUMAN_TEXT, "Too short."])
def test_engine_returns_valid_result(engine_cls, text):
    engine = engine_cls()
    result = engine.analyze(text)
    assert 0.0 <= result.score <= 1.0
    assert result.engine_name == engine.name
    assert engine.engine_type in {
        "neural",
        "statistical",
        "linguistic",
        "embedding",
        "classifier",
    }


@pytest.mark.parametrize("engine_cls", [LinguisticEngine, FormulaicEngine])
def test_stock_phrases_score_higher_than_plain_prose(engine_cls):
    engine = engine_cls()
    assert engine.analyze(AI_TEXT).score > engine.analyze(HUMAN_TEXT).score


def test_vietnamese_lazy_engines_do_not_load_on_english(monkeypatch):
    """On English text, VI-only lazy engines return 0.0 and never load their weights."""
    from app.engines import classifier_faid_vi, classifier_phobert_vi

    def boom():
        raise AssertionError("VI model loaded for English text")

    monkeypatch.setattr(classifier_phobert_vi, "_load_model", boom)
    monkeypatch.setattr(classifier_faid_vi, "_load_model", boom)
    en_text = (
        "The council approved the plan after months of debate, and residents "
        "said nobody had asked them about it."
    )
    for eng in (
        classifier_phobert_vi.ClassifierPhoBertViEngine(),
        classifier_faid_vi.ClassifierFaidViEngine(),
    ):
        result = eng.analyze(en_text)
        assert result.score == 0.0
        assert result.details.startswith("Not run:")
