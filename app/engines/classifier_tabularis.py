import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from app.config import MODEL_REVISIONS
from app.device_manager import gpu_inference_guard, place_model
from app.engines.base import (
    LARGE_MODEL_MAX_WINDOWS,
    BaseEngine,
    FairLock,
    score_in_windows,
)
from app.language import detect_language
from app.model_pool import LOAD_LOCK as _load_lock
from app.schemas import EngineResult, score_to_engine_verdict

_MODEL_NAME = "tabularisai/ai-text-detection"
_REVISION = MODEL_REVISIONS[_MODEL_NAME]
_MAX_LENGTH = 1024
_model = None
_tokenizer = None
_ai_index = 1
_lock = FairLock()


def _resolve_ai_index(model) -> int:
    id2label = getattr(model.config, "id2label", None) or {}
    for idx, label in id2label.items():
        low = str(label).lower()
        if any(tok in low for tok in ("ai", "machine", "generated", "fake")):
            return int(idx)
    return 1


def _load_model():
    global _model, _tokenizer, _ai_index
    if _model is None:
        with _load_lock:
            if _model is None:
                _tokenizer = AutoTokenizer.from_pretrained(
                    _MODEL_NAME, revision=_REVISION
                )
                model = AutoModelForSequenceClassification.from_pretrained(
                    _MODEL_NAME, revision=_REVISION
                )
                _ai_index = _resolve_ai_index(model)
                place_model(model, "Tabularis ModernBERT")
                _model = model
    return _model, _tokenizer


def _score_chunk(text: str, model, tokenizer) -> float:
    device = next(model.parameters()).device
    inputs = tokenizer(
        text, return_tensors="pt", truncation=True, max_length=_MAX_LENGTH
    )
    inputs.pop("token_type_ids", None)
    inputs = {k: v.to(device) for k, v in inputs.items()}
    with gpu_inference_guard(device), torch.inference_mode():
        logits = model(**inputs).logits.float()
    if logits.shape[-1] == 1:
        return torch.sigmoid(logits[0, 0]).item()
    return torch.softmax(logits, dim=-1)[0, _ai_index].item()


def _score_batch(
    texts: list[str], model, tokenizer, batch_size: int = 16
) -> list[float]:
    if not texts:
        return []
    device = next(model.parameters()).device
    scores: list[float] = []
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
        with gpu_inference_guard(device), torch.inference_mode():
            logits = model(**inputs).logits.float()
        if logits.shape[-1] == 1:
            probs = torch.sigmoid(logits[:, 0]).tolist()
        else:
            probs = torch.softmax(logits, dim=-1)[:, _ai_index].tolist()
        scores.extend(float(p) for p in probs)
    return scores


class ClassifierTabularisEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "Tabularis ModernBERT"

    @property
    def description(self) -> str:
        return "ModernBERT-base đa ngôn ngữ (149M, MIT, nạp lazy khi quét tiếng Việt) — 0.933 VI AUC"

    @property
    def code(self) -> str:
        return "TB"

    @property
    def url(self) -> str:
        return "https://huggingface.co/tabularisai/ai-text-detection"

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
                details="Not run: chỉ nạp lazy vào GPU khi phát hiện văn bản tiếng Việt (0 MB VRAM trên tiếng Anh)",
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
            window=1022,
            stride=1020,
            max_windows=LARGE_MODEL_MAX_WINDOWS,
        )

        return EngineResult(
            engine_name=self.name,
            score=round(min(max(score, 0.0), 1.0), 3),
            verdict=score_to_engine_verdict(score),
            details=f"AI probability: {score:.1%} (Tabularis ModernBERT-base, lazy VI GPU)",
            description=self.description,
        )
