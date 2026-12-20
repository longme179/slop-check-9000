"""
Shared GPT-2 Medium & DistilGPT-2 model loaders and forward-pass cache.

Used by Binoculars and Burstiness so both share a single cached GPT-2 pass.
"""

import threading
from collections import OrderedDict

import torch
from transformers import GPT2LMHeadModel, GPT2TokenizerFast

from app.config import GPT2_MODEL, MODEL_REVISIONS
from app.device_manager import gpu_inference_guard, place_model
from app.model_pool import LOAD_LOCK as _load_lock

_DISTIL_NAME = "distilgpt2"
_DISTIL_REVISION = MODEL_REVISIONS[_DISTIL_NAME]

_gpt2_model = None
_gpt2_tokenizer = None
_gpt2_lock = threading.Lock()

_distil_model = None
_distil_tokenizer = None
_distil_lock = threading.Lock()

_cache_lock = threading.Lock()
_cache: OrderedDict[int, dict] = OrderedDict()
_MAX_CACHE = 5

_distil_cache_lock = threading.Lock()
_distil_cache: OrderedDict[int, dict] = OrderedDict()


def _load_gpt2_model():
    global _gpt2_model, _gpt2_tokenizer
    if _gpt2_model is None:
        with _load_lock:
            if _gpt2_model is None:
                _gpt2_tokenizer = GPT2TokenizerFast.from_pretrained(
                    GPT2_MODEL, revision=MODEL_REVISIONS[GPT2_MODEL]
                )
                model = GPT2LMHeadModel.from_pretrained(
                    GPT2_MODEL, revision=MODEL_REVISIONS[GPT2_MODEL]
                )
                place_model(model, "GPT-2 Medium")
                _gpt2_model = model
    return _gpt2_model, _gpt2_tokenizer


def _load_distil_model():
    global _distil_model, _distil_tokenizer
    if _distil_model is None:
        with _load_lock:
            if _distil_model is None:
                _distil_tokenizer = GPT2TokenizerFast.from_pretrained(
                    _DISTIL_NAME, revision=_DISTIL_REVISION
                )
                model = GPT2LMHeadModel.from_pretrained(
                    _DISTIL_NAME, revision=_DISTIL_REVISION
                )
                place_model(model, "DistilGPT-2")
                _distil_model = model
    return _distil_model, _distil_tokenizer


def get_gpt2_outputs(text: str) -> dict:
    """Return cached GPT-2 Medium outputs ('logits', 'loss', 'input_ids', 'n_tokens')."""
    text_hash = hash(text)

    with _cache_lock:
        if text_hash in _cache:
            return _cache[text_hash]

    model, tokenizer = _load_gpt2_model()

    with _gpt2_lock:
        with _cache_lock:
            if text_hash in _cache:
                return _cache[text_hash]

        encodings = tokenizer(
            text, return_tensors="pt", truncation=True, max_length=1024
        )
        input_ids = encodings.input_ids
        n_tokens = input_ids.size(1) - 1

        if n_tokens < 5:
            result = {
                "logits": None,
                "loss": None,
                "input_ids": input_ids,
                "n_tokens": n_tokens,
            }
        else:
            device = next(model.parameters()).device
            device_ids = input_ids.to(device)
            with gpu_inference_guard(device), torch.no_grad():
                outputs = model(device_ids, labels=device_ids)
                result = {
                    "logits": outputs.logits.detach().float().cpu(),
                    "loss": outputs.loss.item(),
                    "input_ids": input_ids.detach(),
                    "n_tokens": n_tokens,
                }

    with _cache_lock:
        _cache[text_hash] = result
        while len(_cache) > _MAX_CACHE:
            _cache.popitem(last=False)

    return result


def get_distil_outputs(text: str) -> dict:
    """Return cached DistilGPT-2 outputs ('loss', 'input_ids', 'n_tokens')."""
    text_hash = hash(text)

    with _distil_cache_lock:
        if text_hash in _distil_cache:
            return _distil_cache[text_hash]

    model, tokenizer = _load_distil_model()

    with _distil_lock:
        with _distil_cache_lock:
            if text_hash in _distil_cache:
                return _distil_cache[text_hash]

        encodings = tokenizer(
            text, return_tensors="pt", truncation=True, max_length=1024
        )
        input_ids = encodings.input_ids

        if input_ids.size(1) < 10:
            result = {
                "loss": None,
                "input_ids": input_ids,
                "n_tokens": input_ids.size(1) - 1,
            }
        else:
            device = next(model.parameters()).device
            device_ids = input_ids.to(device)
            with gpu_inference_guard(device), torch.no_grad():
                outputs = model(device_ids, labels=device_ids)
                result = {
                    "loss": outputs.loss.item(),
                    "input_ids": input_ids.detach(),
                    "n_tokens": input_ids.size(1) - 1,
                }

    with _distil_cache_lock:
        _distil_cache[text_hash] = result
        while len(_distil_cache) > _MAX_CACHE:
            _distil_cache.popitem(last=False)

    return result


def clear_caches(text: str | None = None):
    """Free cached forward passes for `text` (or all entries if None)."""
    if text is None:
        with _cache_lock:
            _cache.clear()
        with _distil_cache_lock:
            _distil_cache.clear()
        return
    text_hash = hash(text)
    with _cache_lock:
        _cache.pop(text_hash, None)
    with _distil_cache_lock:
        _distil_cache.pop(text_hash, None)
