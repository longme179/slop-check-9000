import importlib
import threading
import types

import pytest

from app import main
from app.analyzer import get_engine_list
from app.engine_status import get_health_summary, get_status, reset_status


class _InlineThread:
    def __init__(self, target, daemon=False):
        self._target = target

    def start(self):
        self._target()


@pytest.fixture
def preload(monkeypatch):
    """Run the real preload loop synchronously, with model loaders stubbed out."""
    real_import = importlib.import_module

    def run(failing: str | None = None):
        def fake_import(name, *args, **kwargs):
            if not name.startswith("app.engines."):
                return real_import(name, *args, **kwargs)

            def loader():
                if name.endswith(f".{failing}"):
                    raise RuntimeError("download failed")

            return types.SimpleNamespace(
                _load_model=loader,
                _load_obs_model=loader,
                _load_perf_model=loader,
            )

        reset_status()
        monkeypatch.setattr(importlib, "import_module", fake_import)
        monkeypatch.setattr(threading, "Thread", _InlineThread)
        main._preload_models()
        monkeypatch.undo()
        return get_status()

    return run


def test_preload_marks_every_preloaded_engine_by_its_real_key(preload, monkeypatch):
    monkeypatch.setattr(main, "get_active_gpu_language", lambda: None)
    status = preload()
    engine_keys = {key for key, _, _ in get_engine_list()}

    assert len(status) == 7
    assert set(status).issubset(engine_keys)
    assert all(state["state"] == "loaded" for state in status.values())


def test_a_failing_loader_is_reported_and_does_not_stop_the_others(preload, monkeypatch):
    monkeypatch.setattr(main, "get_active_gpu_language", lambda: None)
    status = preload(failing="classifier_vanguard")

    assert status["classifier_vanguard"] == {
        "state": "failed",
        "error": "download failed",
    }
    assert get_health_summary() == {
        "loaded": 6,
        "failed": ["classifier_vanguard"],
    }


def test_preload_skips_en_only_loaders_when_vi_claimed_gpu(preload, monkeypatch):
    monkeypatch.setattr(main, "get_active_gpu_language", lambda: "vi")
    status = preload()
    engine_keys = {key for key, _, _ in get_engine_list()}

    assert set(status).issubset(engine_keys)
    assert "classifier_voi" not in status
    assert "classifier_vanguard" not in status
    assert {"classifier_gradient", "classifier_mmbert", "modern_binoculars"}.issubset(
        status
    )
