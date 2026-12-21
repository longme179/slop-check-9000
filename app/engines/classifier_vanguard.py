import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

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

_MODEL_NAME = "ShantanuT01/vanguard-ai-text-detector"
_REVISION = MODEL_REVISIONS[_MODEL_NAME]
_MAX_LENGTH = 1024
_model = None
_tokenizer = None
_lock = FairLock()


def _load_model():
    global _model, _tokenizer
    if _model is None:
        request_language_gpu("en")
        with _load_lock:
            if _model is None:
                prepare_language_gpu("en")
                _tokenizer = load_pretrained(
                    AutoTokenizer, _MODEL_NAME, revision=_REVISION
                )
                model = load_pretrained(
                    AutoModelForSequenceClassification, _MODEL_NAME, revision=_REVISION
                )
                place_model(model, "Vanguard ModernBERT")
                _model = model
    return _model, _tokenizer


def _score_chunk(text: str, model, tokenizer) -> float:
    inputs = tokenizer(
        text, return_tensors="pt", truncation=True, max_length=_MAX_LENGTH
    )
    inputs.pop("token_type_ids", None)
    with gpu_for_language(model, "en", "Vanguard ModernBERT") as device:
        inputs = {k: v.to(device) for k, v in inputs.items()}
        with torch.inference_mode():
            logits = model(**inputs).logits.float()
    if logits.shape[-1] == 1:
        return torch.sigmoid(logits[0, 0]).item()
    return torch.softmax(logits, dim=-1)[0, 1].item()


def _score_batch(
    texts: list[str], model, tokenizer, batch_size: int = 16
) -> list[float]:
    if not texts:
        return []
    scores: list[float] = []
    with gpu_for_language(model, "en", "Vanguard ModernBERT") as device:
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
            with torch.inference_mode():
                logits = model(**inputs).logits.float()
            if logits.shape[-1] == 1:
                probs = torch.sigmoid(logits[:, 0]).tolist()
            else:
                probs = torch.softmax(logits, dim=-1)[:, 1].tolist()
            scores.extend(float(p) for p in probs)
    return scores


class ClassifierVanguardEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "Vanguard ModernBERT"

    @property
    def description(self) -> str:
        return "ModernBERT-large (395M, 8K context, MIT) — 0.990 EN AUC, 92.5% recall @1% FPR"

    @property
    def code(self) -> str:
        return "VG"

    @property
    def url(self) -> str:
        return "https://huggingface.co/ShantanuT01/vanguard-ai-text-detector"

    def analyze_batch(self, texts: list[str], batch_size: int = 16) -> list[float]:
        """Batch-score multiple English texts/sentences on GPU or CPU."""
        if not texts:
            return []
        model, tokenizer = _load_model()
        with _lock:
            return _score_batch(texts, model, tokenizer, batch_size=batch_size)

    def analyze(self, text: str) -> EngineResult:
        if detect_language(text) == "vi":
            return EngineResult(
                engine_name=self.name,
                score=0.0,
                verdict=score_to_engine_verdict(0.0),
                details="Not run: Vanguard ModernBERT is English-only (skipped on Vietnamese text)",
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
            details=f"AI probability: {score:.1%} (Vanguard ModernBERT-large)",
            description=self.description,
        )
