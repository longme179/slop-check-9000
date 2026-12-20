import math
import os
import threading
from pathlib import Path

import numpy as np

from app.config import MODEL_REVISIONS
from app.engines.base import BaseEngine, FairLock, window_starts
from app.engines.classifier_sloptotal_fast import normalize_for_fast_detector
from app.schemas import EngineResult, score_to_engine_verdict

_MODEL_NAME = "sloptotal/multilingual-fast-ai-detector"
_REVISION = MODEL_REVISIONS[_MODEL_NAME]
_ALLOW_PATTERNS = [
    "onnx/model_int8.onnx",
    "tokenizer.json",
    "tokenizer_config.json",
    "calibration.json",
]
_MAX_TOKENS = 512
_MAX_WINDOWS = 2

_session = None
_tokenizer = None
_input_names: set[str] = set()
_load_lock = threading.Lock()
_lock = FairLock()


def _resolve_snapshot_dir() -> Path:
    from huggingface_hub import snapshot_download

    try:
        return Path(
            snapshot_download(
                _MODEL_NAME,
                revision=_REVISION,
                allow_patterns=_ALLOW_PATTERNS,
                local_files_only=True,
            )
        )
    except Exception:
        return Path(
            snapshot_download(
                _MODEL_NAME,
                revision=_REVISION,
                allow_patterns=_ALLOW_PATTERNS,
            )
        )


def _load_model():
    global _session, _tokenizer, _input_names
    if _session is None:
        with _load_lock:
            if _session is None:
                import onnxruntime as ort
                from tokenizers import Tokenizer

                snap_dir = _resolve_snapshot_dir()
                onnx_path = snap_dir / "onnx" / "model_int8.onnx"
                tok_path = snap_dir / "tokenizer.json"

                tok = Tokenizer.from_file(str(tok_path))
                tok.no_padding()
                tok.no_truncation()

                options = ort.SessionOptions()
                options.enable_cpu_mem_arena = False
                options.intra_op_num_threads = min(4, max(2, (os.cpu_count() or 4) // 2))
                options.inter_op_num_threads = 1
                session = ort.InferenceSession(
                    str(onnx_path),
                    options,
                    providers=["CPUExecutionProvider"],
                )
                _input_names = {inp.name for inp in session.get_inputs()}
                _tokenizer = tok
                _session = session
    return _session, _tokenizer


def _logit_to_prob(logit: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, logit))))


def _run_ids(session, ids: list[int], mask: list[int]) -> float:
    feed = {
        "input_ids": np.array([ids], dtype=np.int64),
        "attention_mask": np.array([mask], dtype=np.int64),
    }
    outputs = session.run(None, {k: v for k, v in feed.items() if k in _input_names})
    return float(np.asarray(outputs[0]).reshape(-1)[0])


def _score_one(text: str, session, tokenizer) -> tuple[float, int, int]:
    """Return (probability, raw_token_count, windows_used) for one normalized text."""
    clean = normalize_for_fast_detector(text)
    enc = tokenizer.encode(clean)
    raw_len = len(enc.ids)
    if raw_len == 0:
        return 0.0, 0, 0

    if raw_len <= _MAX_TOKENS:
        logit = _run_ids(session, enc.ids, enc.attention_mask)
        return _logit_to_prob(logit), raw_len, 1

    cls_id = enc.ids[0]
    sep_id = enc.ids[-1]
    inner = enc.ids[1:-1] if raw_len > 2 else enc.ids
    win = _MAX_TOKENS - 2
    starts = window_starts(len(inner), win, win, max_windows=_MAX_WINDOWS)
    probs: list[float] = []
    for start in starts:
        chunk = [cls_id, *inner[start : start + win], sep_id]
        logit = _run_ids(session, chunk, [1] * len(chunk))
        probs.append(_logit_to_prob(logit))
    return (sum(probs) / len(probs) if probs else 0.0), raw_len, len(probs)


class ClassifierMmBertEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "Multilingual mmBERT"

    @property
    def description(self) -> str:
        return "mmBERT-base 307M ONNX INT8 chạy CPU (0 MB VRAM, MIT) — 0.989 EN AUC, 0% FP trên người Việt"

    @property
    def code(self) -> str:
        return "MM"

    @property
    def url(self) -> str:
        return "https://huggingface.co/sloptotal/multilingual-fast-ai-detector"

    def analyze_batch(self, texts: list[str]) -> list[float]:
        """Score multiple short texts on CPU using dynamic single-sample passes."""
        if not texts:
            return []
        session, tokenizer = _load_model()
        with _lock:
            return [_score_one(t, session, tokenizer)[0] for t in texts]

    def analyze(self, text: str) -> EngineResult:
        try:
            session, tokenizer = _load_model()
        except Exception as e:
            return EngineResult(
                engine_name=self.name,
                score=0.0,
                verdict=score_to_engine_verdict(0.0),
                details=f"Model loading failed: {e}",
                description=self.description,
            )

        with _lock:
            prob, raw_len, windows = _score_one(text, session, tokenizer)

        if raw_len == 0:
            return EngineResult(
                engine_name=self.name,
                score=0.0,
                verdict=score_to_engine_verdict(0.0),
                details="Empty text after normalization",
                description=self.description,
            )

        score = round(min(max(prob, 0.0), 1.0), 3)
        win_note = f", {windows} windows" if windows > 1 else ""
        return EngineResult(
            engine_name=self.name,
            score=score,
            verdict=score_to_engine_verdict(score),
            details=f"AI probability: {prob:.1%} (mmBERT-base ONNX INT8 CPU, {raw_len} tokens{win_note})",
            description=self.description,
        )
