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
from app.model_pool import LOAD_LOCK as _load_lock
from app.schemas import EngineResult, score_to_engine_verdict

_MODEL_NAME = "ShantanuT01/gradient-ai-text-detector"
_REVISION = MODEL_REVISIONS[_MODEL_NAME]
_model = None
_tokenizer = None
_lock = FairLock()


def _load_model():
    global _model, _tokenizer
    if _model is None:
        with _load_lock:
            if _model is None:
                _tokenizer = AutoTokenizer.from_pretrained(
                    _MODEL_NAME, revision=_REVISION
                )
                model = AutoModelForSequenceClassification.from_pretrained(
                    _MODEL_NAME, revision=_REVISION
                )
                place_model(model, "Gradient DeBERTa")
                _model = model
    return _model, _tokenizer


def _score_chunk(text: str, model, tokenizer) -> float:
    device = next(model.parameters()).device
    inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
    inputs = {k: v.to(device) for k, v in inputs.items()}
    with gpu_inference_guard(device), torch.inference_mode():
        logits = model(**inputs).logits.float()
    if logits.shape[-1] == 1:
        return torch.sigmoid(logits[0, 0]).item()
    return torch.softmax(logits, dim=-1)[0, 1].item()


class ClassifierGradientEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "Gradient DeBERTa"

    @property
    def description(self) -> str:
        return "DeBERTa-v3-large (435M, MIT) trained on DACTYL/LLMTrace/MAGA — 0.998 AUC, low false-positive rate"

    @property
    def code(self) -> str:
        return "GR"

    @property
    def url(self) -> str:
        return "https://huggingface.co/ShantanuT01/gradient-ai-text-detector"

    def analyze(self, text: str) -> EngineResult:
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
            stride=510,
            max_windows=LARGE_MODEL_MAX_WINDOWS,
        )

        return EngineResult(
            engine_name=self.name,
            score=round(min(max(score, 0.0), 1.0), 3),
            verdict=score_to_engine_verdict(score),
            details=f"AI probability: {score:.1%} (Gradient DeBERTa-v3-large)",
            description=self.description,
        )
