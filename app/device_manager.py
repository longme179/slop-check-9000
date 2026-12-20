"""CUDA dtype selection, VRAM-budget model placement, Sleep/Wake GPU, and inference guard."""

import gc
import importlib
import logging
import os
import threading
from contextlib import nullcontext

import torch

from app.autoconfig import get_device
from app.engine_status import reset_status
from app.model_pool import LOAD_LOCK

log = logging.getLogger("sloptotal.device_manager")

_GPU_INFERENCE_LOCK = threading.Lock()
_DEFAULT_RESERVE_MB = 1024
_LOW_VRAM_THRESHOLD_GB = 10.0
_gpu_sleeping = False

_DTYPE_MAP = {
    "bfloat16": torch.bfloat16,
    "bf16": torch.bfloat16,
    "float16": torch.float16,
    "fp16": torch.float16,
    "float32": torch.float32,
    "fp32": torch.float32,
}

# Engine modules holding PyTorch model references that can be released on Sleep GPU.
_PYTORCH_ENGINE_ATTRS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("app.engines.classifier_desklib", ("_model",)),
    ("app.engines.classifier_superannotate", ("_model",)),
    ("app.engines.classifier_remodetect", ("_model",)),
    ("app.engines.perplexity", ("_model",)),
    ("app.engines.cross_perplexity", ("_distil_model",)),
    ("app.engines.classifier_fakespot", ("_model",)),
    ("app.engines.classifier_tmr", ("_model",)),
    ("app.engines.classifier_chatgpt", ("_model",)),
    ("app.engines.classifier_openai", ("_model",)),
    ("app.engines.classifier_e5", ("_model",)),
    ("app.engines.classifier_bert_raid", ("_model",)),
)


def get_cuda_dtype() -> torch.dtype:
    """Select CUDA model dtype. 'auto' picks bfloat16 on <10 GB GPUs when supported."""
    raw = os.getenv("SLOPTOTAL_CUDA_DTYPE", "auto").strip().lower()
    if raw in _DTYPE_MAP:
        return _DTYPE_MAP[raw]
    if torch.cuda.is_available():
        try:
            total_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
            if total_gb < _LOW_VRAM_THRESHOLD_GB and torch.cuda.is_bf16_supported():
                return torch.bfloat16
        except Exception:
            pass
    return torch.float32


def _vram_reserve_bytes() -> int:
    try:
        mb = int(os.getenv("SLOPTOTAL_VRAM_RESERVE_MB", str(_DEFAULT_RESERVE_MB)))
    except ValueError:
        mb = _DEFAULT_RESERVE_MB
    return max(mb, 0) * 1024 * 1024


def place_model(model, name: str = "model"):
    """Put model in eval mode on CUDA if it fits within VRAM reserve, else CPU fp32."""
    global _gpu_sleeping
    model.eval()
    device = get_device()
    if device != "cuda" or not hasattr(model, "parameters"):
        return model.to(device)

    dtype = get_cuda_dtype()
    elem_size = torch.tensor([], dtype=dtype).element_size()
    est_bytes = sum(p.numel() for p in model.parameters()) * elem_size
    reserve_bytes = _vram_reserve_bytes()

    try:
        free_bytes, _ = torch.cuda.mem_get_info()
    except Exception:
        free_bytes = None

    if free_bytes is not None and free_bytes - est_bytes < reserve_bytes:
        log.info(
            f"{name}: keeping on cpu (fp32) — free VRAM {free_bytes // 1048576} MiB "
            f"< est {est_bytes // 1048576} MiB + reserve {reserve_bytes // 1048576} MiB"
        )
        return model.to(device="cpu", dtype=torch.float32)

    try:
        model.to(device="cuda", dtype=dtype)
        _gpu_sleeping = False
        log.info(
            f"{name}: placed on cuda ({str(dtype).removeprefix('torch.')}, "
            f"~{est_bytes // 1048576} MiB)"
        )
        return model
    except torch.OutOfMemoryError:
        log.warning(f"{name}: CUDA OOM during placement; falling back to cpu (fp32)")
        model.to(device="cpu", dtype=torch.float32)
        torch.cuda.empty_cache()
        return model


def gpu_inference_guard(device):
    """Serialize CUDA forward passes so concurrent threads never spike activation VRAM."""
    if getattr(device, "type", str(device)) == "cuda":
        return _GPU_INFERENCE_LOCK
    return nullcontext()


def get_vram_status() -> dict:
    """Return current GPU/VRAM usage and dtype info for the local HUD."""
    device = get_device()
    info = {
        "device": device,
        "dtype": str(get_cuda_dtype()).removeprefix("torch.")
        if device == "cuda"
        else "float32",
        "gpu_name": None,
        "vram_used_mb": 0,
        "vram_free_mb": 0,
        "vram_total_mb": 0,
        "sleeping": _gpu_sleeping,
    }
    if torch.cuda.is_available():
        try:
            info["gpu_name"] = torch.cuda.get_device_name(0)
            free_b, total_b = torch.cuda.mem_get_info()
            used_b = max(total_b - free_b, 0)
            info["vram_used_mb"] = round(used_b / (1024**2))
            info["vram_free_mb"] = round(free_b / (1024**2))
            info["vram_total_mb"] = round(total_b / (1024**2))
        except Exception:
            pass
    return info


def unload_all_models() -> dict:
    """Release all loaded PyTorch models from VRAM & RAM (Sleep GPU mode).

    Models reload automatically from local disk cache on the next scan or warmup.
    """
    global _gpu_sleeping
    unloaded = 0
    with LOAD_LOCK, _GPU_INFERENCE_LOCK:
        try:
            from app.engines import gpt2_cache

            gpt2_cache.clear_caches()
        except Exception:
            pass

        for module_path, attrs in _PYTORCH_ENGINE_ATTRS:
            try:
                mod = importlib.import_module(module_path)
            except Exception:
                continue
            for attr in attrs:
                if getattr(mod, attr, None) is not None:
                    setattr(mod, attr, None)
                    unloaded += 1
            pool = getattr(mod, "_pool", None)
            if pool is not None:
                with pool._init_lock:
                    while not pool._pool.empty():
                        pool._pool.get_nowait()
                    pool._ready.clear()

        reset_status()
        gc.collect()
        if torch.cuda.is_available():
            try:
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
            except Exception:
                pass
        _gpu_sleeping = True

    log.info(f"Sleep GPU complete: unloaded {unloaded} model(s)")
    return {"unloaded": unloaded, **get_vram_status()}
