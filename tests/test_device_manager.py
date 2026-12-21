"""Unit tests for VRAM-aware model placement and GPU inference guard."""

import torch
import torch.nn as nn

from app import device_manager


class _MockModel:
    """Matches _FakeModel in test_model_loading.py (no parameters())."""

    def __init__(self):
        self.device = None

    def eval(self):
        return self

    def to(self, device):
        self.device = device
        return self


def test_place_model_supports_mock_objects(monkeypatch):
    monkeypatch.setattr(device_manager, "get_device", lambda: "cuda")
    m = _MockModel()
    assert device_manager.place_model(m, "mock") is m
    assert m.device == "cuda"


def test_place_model_spills_to_cpu_when_vram_below_reserve(monkeypatch):
    monkeypatch.setattr(device_manager, "get_device", lambda: "cuda")
    monkeypatch.setattr(device_manager, "get_cuda_dtype", lambda: torch.bfloat16)
    monkeypatch.setenv("SLOPCHECK_VRAM_RESERVE_MB", "1024")
    # Simulate only 512 MiB free VRAM -> below 1024 MiB reserve
    monkeypatch.setattr(
        torch.cuda, "mem_get_info", lambda: (512 * 1024 * 1024, 6144 * 1024 * 1024)
    )
    m = nn.Linear(16, 16)
    placed = device_manager.place_model(m, "tiny")
    assert next(placed.parameters()).device.type == "cpu"
    assert next(placed.parameters()).dtype == torch.float32


def test_place_model_falls_back_to_cpu_on_cuda_oom(monkeypatch):
    monkeypatch.setattr(device_manager, "get_device", lambda: "cuda")
    monkeypatch.setattr(device_manager, "get_cuda_dtype", lambda: torch.bfloat16)
    monkeypatch.setenv("SLOPCHECK_VRAM_RESERVE_MB", "0")
    monkeypatch.setattr(
        torch.cuda, "mem_get_info", lambda: (4096 * 1024 * 1024, 6144 * 1024 * 1024)
    )
    emptied = []
    monkeypatch.setattr(torch.cuda, "empty_cache", lambda: emptied.append(True))

    m = nn.Linear(16, 16)
    orig_to = m.to

    def flaky_to(*args, **kwargs):
        if kwargs.get("device") == "cuda":
            raise torch.OutOfMemoryError("simulated OOM")
        return orig_to(*args, **kwargs)

    monkeypatch.setattr(m, "to", flaky_to)
    placed = device_manager.place_model(m, "oom-test")
    assert next(placed.parameters()).device.type == "cpu"
    assert next(placed.parameters()).dtype == torch.float32
    assert emptied == [True]


def test_gpu_inference_guard_returns_lock_only_for_cuda():
    assert device_manager.gpu_inference_guard(torch.device("cuda", 0)) is (
        device_manager._GPU_INFERENCE_LOCK
    )
    with device_manager.gpu_inference_guard(torch.device("cpu")):
        pass


def test_get_vram_status_and_unload_on_cpu(monkeypatch):
    monkeypatch.setattr(device_manager, "get_device", lambda: "cpu")
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    status = device_manager.get_vram_status()
    assert status["device"] == "cpu"
    assert status["dtype"] == "float32"

    res = device_manager.unload_all_models()
    assert res["sleeping"] is True
    assert res["unloaded"] >= 0


def test_gpu_for_language_is_noop_on_cpu(monkeypatch):
    monkeypatch.setattr(device_manager, "get_device", lambda: "cpu")
    m = nn.Linear(8, 8)
    with device_manager.gpu_for_language(m, "vi", "fake-vi") as dev:
        assert dev.type == "cpu"
    device_manager.prepare_language_gpu("vi")


def test_request_and_reset_active_gpu_language(monkeypatch):
    monkeypatch.setattr(device_manager, "get_device", lambda: "cuda")
    monkeypatch.setattr(device_manager, "_gpu_sleeping", False)
    monkeypatch.setattr(device_manager, "_active_gpu_lang", None)

    device_manager.request_language_gpu("vi")
    assert device_manager.get_active_gpu_language() == "vi"

    device_manager.request_language_gpu("en")
    assert device_manager.get_active_gpu_language() == "en"

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    res = device_manager.unload_all_models()
    assert res["active_lang"] is None
    assert device_manager.get_active_gpu_language() is None


def test_load_pretrained_prefers_local_cache_then_falls_back():
    from app.model_pool import load_pretrained

    calls: list[dict] = []

    class _HitLoader:
        @staticmethod
        def from_pretrained(model_id, **kwargs):
            calls.append({"model_id": model_id, **kwargs})
            return "cached-model"

    assert load_pretrained(_HitLoader, "org/model", revision="abc123") == "cached-model"
    assert calls == [{"model_id": "org/model", "revision": "abc123", "local_files_only": True}]

    calls.clear()

    class _MissLoader:
        @staticmethod
        def from_pretrained(model_id, **kwargs):
            calls.append({"model_id": model_id, **kwargs})
            if kwargs.get("local_files_only"):
                raise OSError("not in local cache")
            return "downloaded-model"

    assert (
        load_pretrained(_MissLoader, "org/new", revision="def456") == "downloaded-model"
    )
    assert calls == [
        {"model_id": "org/new", "revision": "def456", "local_files_only": True},
        {"model_id": "org/new", "revision": "def456"},
    ]


