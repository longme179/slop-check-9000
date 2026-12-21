"""Shared Qwen2.5-0.5B Base + Instruct cache for zero-shot statistical detectors.

Runs ONE memory-safe forward pass (chunked fp32 over 64-token slices so activation
VRAM stays <= ~340 MiB on 6 GB GPUs) and caches compact scalar metrics for
Modern Binoculars, Fast-DetectGPT, and Lastde++ (0 extra VRAM, ~0.01ms hit).
"""

from __future__ import annotations

import hashlib
import math
import threading
from collections import OrderedDict

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from app.config import MODEL_REVISIONS
from app.device_manager import gpu_inference_guard, place_model
from app.model_pool import LOAD_LOCK as _load_lock
from app.model_pool import load_pretrained

_BASE_NAME = "Qwen/Qwen2.5-0.5B"
_MODEL_NAME = "Qwen/Qwen2.5-0.5B-Instruct"
_OBS_REVISION = MODEL_REVISIONS[_BASE_NAME]
_PERF_REVISION = MODEL_REVISIONS[_MODEL_NAME]

_MAX_LENGTH = 512
_CHUNK_TOKENS = 64
_CACHE_MAX = 32

_obs_model = None
_perf_model = None
_tokenizer = None
_pass_lock = threading.Lock()
_cache: OrderedDict[str, dict] = OrderedDict()


def _load_obs_model():
    global _obs_model, _tokenizer
    if _obs_model is None:
        with _load_lock:
            if _obs_model is None:
                if _tokenizer is None:
                    _tokenizer = load_pretrained(
                        AutoTokenizer, _MODEL_NAME, revision=_PERF_REVISION
                    )
                model = load_pretrained(
                    AutoModelForCausalLM, _BASE_NAME, revision=_OBS_REVISION
                )
                place_model(model, "Qwen2.5-0.5B Observer")
                _obs_model = model
    return _obs_model, _tokenizer


def _load_perf_model():
    global _perf_model, _tokenizer
    if _perf_model is None:
        with _load_lock:
            if _perf_model is None:
                if _tokenizer is None:
                    _tokenizer = load_pretrained(
                        AutoTokenizer, _MODEL_NAME, revision=_PERF_REVISION
                    )
                model = load_pretrained(
                    AutoModelForCausalLM, _MODEL_NAME, revision=_PERF_REVISION
                )
                place_model(model, "Qwen2.5-0.5B-Instruct Performer")
                _perf_model = model
    return _perf_model, _tokenizer


def clear_caches() -> None:
    """Drop cached scalar pass results (called on Sleep GPU)."""
    with _pass_lock:
        _cache.clear()


def sigmoid_norm(raw: float, center: float, scale: float) -> float:
    z = max(-20.0, min(20.0, (raw - center) / scale))
    return 1.0 / (1.0 + math.exp(-z))


def _compute_metrics(text: str) -> dict:
    obs, tok = _load_obs_model()
    perf, _ = _load_perf_model()

    enc = tok(text, return_tensors="pt", truncation=True, max_length=_MAX_LENGTH)
    input_ids = enc["input_ids"]
    seq_len = int(input_ids.shape[1]) - 1
    if seq_len < 10:
        return {"n_tokens": seq_len}

    obs_dev = next(obs.parameters()).device
    perf_dev = next(perf.parameters()).device

    # Guard on CUDA if either model is on GPU so concurrent threads never spike VRAM.
    guard_dev = obs_dev if obs_dev.type == "cuda" else perf_dev
    with gpu_inference_guard(guard_dev), torch.inference_mode():
        obs_logits = obs(input_ids=input_ids.to(obs_dev)).logits[0, :-1]
        perf_logits = perf(input_ids=input_ids.to(perf_dev)).logits[0, :-1]
        if obs_logits.device != perf_logits.device:
            obs_logits = obs_logits.to(perf_logits.device)

        v_min = min(obs_logits.shape[-1], perf_logits.shape[-1])
        targets_all = input_ids[0, 1:].to(perf_logits.device).clamp(max=v_min - 1)

        # Process in 64-token slices in fp32 -> exact precision, <= ~37 MiB slice activation.
        sum_ll_perf = 0.0
        sum_xppl_op = 0.0
        sum_mu_self = 0.0
        sum_var_self = 0.0
        sum_mu_cross = 0.0
        sum_var_cross = 0.0
        ll_parts: list[np.ndarray] = []

        for start in range(0, seq_len, _CHUNK_TOKENS):
            end = min(start + _CHUNK_TOKENS, seq_len)
            t_slice = targets_all[start:end]

            o_lp = torch.log_softmax(obs_logits[start:end, :v_min].float(), dim=-1)
            p_lp = torch.log_softmax(perf_logits[start:end, :v_min].float(), dim=-1)
            o_p = o_lp.exp()
            p_p = p_lp.exp()

            ll_p = p_lp.gather(-1, t_slice.unsqueeze(-1)).squeeze(-1)
            ll_parts.append(ll_p.cpu().numpy())

            sum_ll_perf += float(ll_p.sum().item())
            xp_slice = -(o_p * p_lp).sum(-1)
            sum_xppl_op += float(xp_slice.sum().item())

            mu_c = -xp_slice
            var_c = ((o_p * p_lp.square()).sum(-1) - mu_c.square()).clamp(min=0.0)
            sum_mu_cross += float(mu_c.sum().item())
            sum_var_cross += float(var_c.sum().item())

            mu_s = (p_p * p_lp).sum(-1)
            var_s = ((p_p * p_lp.square()).sum(-1) - mu_s.square()).clamp(min=0.0)
            sum_mu_self += float(mu_s.sum().item())
            sum_var_self += float(var_s.sum().item())

            del o_lp, p_lp, o_p, p_p

        del obs_logits, perf_logits

    ppl_perf = -sum_ll_perf / seq_len
    xppl_op = sum_xppl_op / seq_len
    bino_ratio = ppl_perf / max(xppl_op, 1e-6)
    fdgpt_self = (sum_ll_perf - sum_mu_self) / math.sqrt(max(sum_var_self, 1e-6))
    fdgpt_cross = (sum_ll_perf - sum_mu_cross) / math.sqrt(max(sum_var_cross, 1e-6))

    seq = np.concatenate(ll_parts)
    stds = []
    for w in (4, 8):
        n_win = len(seq) // w
        if n_win >= 2:
            blocks = seq[: n_win * w].reshape(n_win, w)
            stds.append(float(np.mean(np.std(blocks, axis=1))))
    agg_div = float(np.mean(stds)) if stds else float(np.std(seq))
    lastde = float(np.mean(seq)) / (1.0 + agg_div)

    return {
        "n_tokens": seq_len,
        "ppl": round(ppl_perf, 4),
        "xppl": round(xppl_op, 4),
        "bino_ratio": round(bino_ratio, 5),
        "bino_neg": round(-bino_ratio, 5),
        "fdgpt_self": round(fdgpt_self, 5),
        "fdgpt_cross": round(fdgpt_cross, 5),
        "lastde": round(lastde, 5),
    }


def get_slm_metrics(text: str) -> dict:
    """Return shared zero-shot metrics for `text`, running at most one forward pass."""
    key = hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:24]
    with _pass_lock:
        hit = _cache.get(key)
        if hit is not None:
            _cache.move_to_end(key)
            return hit
        metrics = _compute_metrics(text)
        _cache[key] = metrics
        while len(_cache) > _CACHE_MAX:
            _cache.popitem(last=False)
        return metrics
