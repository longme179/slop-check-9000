import json
from pathlib import Path

import torch
from transformers import AutoModel, AutoTokenizer

from app.config import MODEL_REVISIONS
from app.device_manager import (
    gpu_for_language,
    place_model,
    prepare_language_gpu,
    request_language_gpu,
)
from app.engines.base import (
    LARGE_MODEL_MAX_WINDOWS,
    BaseEngine,
    FairLock,
    score_in_windows,
)
from app.language import detect_language
from app.model_pool import LOAD_LOCK as _load_lock
from app.model_pool import load_pretrained
from app.schemas import EngineResult, score_to_engine_verdict

_MODEL_NAME = "ngocminhta/faid-v1"
_REVISION = MODEL_REVISIONS[_MODEL_NAME]
_MAX_LENGTH = 512
_HEAD_PATH = Path(__file__).resolve().parent.parent / "faid_vi_head.json"
_model = None
_tokenizer = None
_head_w: torch.Tensor | None = None
_head_b: float = 0.0
_lock = FairLock()


def _load_head() -> tuple[torch.Tensor, float]:
    global _head_w, _head_b
    if _head_w is None:
        data = json.loads(_HEAD_PATH.read_text(encoding="utf-8"))
        _head_w = torch.tensor(data["weights"], dtype=torch.float32)
        _head_b = float(data["bias"])
    return _head_w, _head_b


def _load_model():
    global _model, _tokenizer
    if _model is None:
        request_language_gpu("vi")
        with _load_lock:
            if _model is None:
                _load_head()
                prepare_language_gpu("vi")
                _tokenizer = load_pretrained(
                    AutoTokenizer, _MODEL_NAME, revision=_REVISION
                )
                model = load_pretrained(
                    AutoModel, _MODEL_NAME, revision=_REVISION
                )
                place_model(model, "FAID-v1 XLM-R VI")
                _model = model
    return _model, _tokenizer


def _embed_and_score(inputs: dict, model, head_w: torch.Tensor, head_b: float) -> list[float]:
    with torch.inference_mode():
        out = model(**inputs).last_hidden_state.float()
        mask = inputs["attention_mask"].unsqueeze(-1).float()
        pooled = (out * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1.0)
        pooled = torch.nn.functional.normalize(pooled, dim=-1)
        w = head_w.to(pooled.device)
        logits = pooled @ w + head_b
        probs = torch.sigmoid(logits).tolist()
    return [float(p) for p in probs]


def _score_chunk(text: str, model, tokenizer) -> float:
    head_w, head_b = _load_head()
    inputs = tokenizer(
        text, return_tensors="pt", truncation=True, max_length=_MAX_LENGTH
    )
    inputs.pop("token_type_ids", None)
    with gpu_for_language(model, "vi", "FAID-v1 XLM-R VI") as device:
        inputs = {k: v.to(device) for k, v in inputs.items()}
        return _embed_and_score(inputs, model, head_w, head_b)[0]


def _score_batch(
    texts: list[str], model, tokenizer, batch_size: int = 16
) -> list[float]:
    if not texts:
        return []
    head_w, head_b = _load_head()
    scores: list[float] = []
    with gpu_for_language(model, "vi", "FAID-v1 XLM-R VI") as device:
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            inputs = tokenizer(
                batch,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=_MAX_LENGTH,
            )
            inputs.pop("token_type_ids", None)
            inputs = {k: v.to(device) for k, v in inputs.items()}
            scores.extend(_embed_and_score(inputs, model, head_w, head_b))
    return scores


class ClassifierFaidViEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "FAID-v1 XLM-R VI"

    @property
    def description(self) -> str:
        return "FAID-v1 XLM-RoBERTa contrastive encoder (279M, MIT, lazy GPU with EN/VI VRAM swap) — strong on Vietnamese academic & Gemini prose"

    @property
    def code(self) -> str:
        return "FA"

    @property
    def url(self) -> str:
        return "https://huggingface.co/ngocminhta/faid-v1"

    def analyze_batch(self, texts: list[str], batch_size: int = 16) -> list[float]:
        """Batch-score multiple Vietnamese texts/sentences on GPU or CPU."""
        if not texts:
            return []
        model, tokenizer = _load_model()
        with _lock:
            return _score_batch(texts, model, tokenizer, batch_size=batch_size)

    def analyze(self, text: str) -> EngineResult:
        if detect_language(text) != "vi":
            return EngineResult(
                engine_name=self.name,
                score=0.0,
                verdict=score_to_engine_verdict(0.0),
                details="Not run: FAID-v1 XLM-R VI loads lazily on GPU for Vietnamese text only (0 MB VRAM on English)",
                description=self.description,
            )

        try:
            model, tokenizer = _load_model()
        except Exception as e:
            return EngineResult(
                engine_name=self.name,
                score=0.0,
                verdict=score_to_engine_verdict(0.0),
                details=f"Model loading failed: {e}",
                description=self.description,
            )

        score = score_in_windows(
            text,
            tokenizer,
            lambda chunk: _score_chunk(chunk, model, tokenizer),
            _lock,
            window=510,
            stride=510,
            max_windows=LARGE_MODEL_MAX_WINDOWS,
        )

        return EngineResult(
            engine_name=self.name,
            score=round(min(max(score, 0.0), 1.0), 3),
            verdict=score_to_engine_verdict(score),
            details=f"AI probability: {score:.1%} (FAID-v1 XLM-R contrastive, lazy VI GPU)",
            description=self.description,
        )
