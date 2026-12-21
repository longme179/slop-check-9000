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

_MODEL_NAME = "JuniorThanh/phobert-large-vietnamese-news-ai-detection"
_REVISION = MODEL_REVISIONS[_MODEL_NAME]
_MAX_LENGTH = 256
_model = None
_tokenizer = None
_lock = FairLock()


def _load_model():
    global _model, _tokenizer
    if _model is None:
        request_language_gpu("vi")
        with _load_lock:
            if _model is None:
                prepare_language_gpu("vi")
                _tokenizer = load_pretrained(
                    AutoTokenizer, _MODEL_NAME, revision=_REVISION
                )
                model = load_pretrained(
                    AutoModelForSequenceClassification, _MODEL_NAME, revision=_REVISION
                )
                place_model(model, "PhoBERT-large VI")
                _model = model
    return _model, _tokenizer


def _score_chunk(text: str, model, tokenizer) -> float:
    inputs = tokenizer(
        text, return_tensors="pt", truncation=True, max_length=_MAX_LENGTH
    )
    inputs.pop("token_type_ids", None)
    with gpu_for_language(model, "vi", "PhoBERT-large VI") as device:
        inputs = {k: v.to(device) for k, v in inputs.items()}
        with torch.inference_mode():
            logits = model(**inputs).logits.float()
    if logits.shape[-1] == 1:
        return float(torch.sigmoid(logits[0, 0]).item())
    return float(torch.softmax(logits, dim=-1)[0, 1].item())


def _score_batch(
    texts: list[str], model, tokenizer, batch_size: int = 16
) -> list[float]:
    if not texts:
        return []
    scores: list[float] = []
    with gpu_for_language(model, "vi", "PhoBERT-large VI") as device:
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


class ClassifierPhoBertViEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "PhoBERT-large VI"

    @property
    def description(self) -> str:
        return "Native Vietnamese PhoBERT-large (370M, MIT, lazy GPU with EN/VI VRAM swap) — 0.958 VI news & 0.911 Gemini VI AUC"

    @property
    def code(self) -> str:
        return "PB"

    @property
    def url(self) -> str:
        return "https://huggingface.co/JuniorThanh/phobert-large-vietnamese-news-ai-detection"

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
                details="Not run: PhoBERT-large VI loads lazily on GPU for Vietnamese text only (0 MB VRAM on English)",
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
            window=254,
            stride=252,
            max_windows=LARGE_MODEL_MAX_WINDOWS,
        )

        return EngineResult(
            engine_name=self.name,
            score=round(min(max(score, 0.0), 1.0), 3),
            verdict=score_to_engine_verdict(score),
            details=f"AI probability: {score:.1%} (PhoBERT-large VI, lazy GPU)",
            description=self.description,
        )
