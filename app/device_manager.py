"""CUDA dtype selection, VRAM-budget model placement, and GPU inference guard."""

import logging
import os
import threading
from contextlib import nullcontext

import torch

from app.autoconfig import get_device

log = logging.getLogger("sloptotal.device_manager")

_GPU_INFERENCE_LOCK = threading.Lock()
_DEFAULT_RESERVE_MB = 1024
_LOW_VRAM_THRESHOLD_GB = 10.0

_DTYPE_MAP = {
    "bfloat16": torch.bfloat16,
    "bf16": torch.bfloat16,
    "float16": torch.float16,
    "fp16": torch.float16,
    "float32": torch.float32,
    "fp32": torch.float32,
}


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
