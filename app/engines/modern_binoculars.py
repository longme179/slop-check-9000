from app.engines.base import BaseEngine
from app.engines.slm_cache import get_slm_metrics, sigmoid_norm
from app.language import detect_language
from app.schemas import EngineResult, score_to_engine_verdict


class ModernBinocularsEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "Modern Binoculars"

    @property
    def description(self) -> str:
        return "Zero-shot PPL/X-PPL dùng cặp Qwen2.5-0.5B Base+Instruct (Apache-2.0) — 0.925 AUC tiếng Việt, chống lỗi thời LLM mới"

    @property
    def code(self) -> str:
        return "MB"

    @property
    def engine_type(self) -> str:
        return "statistical"

    @property
    def url(self) -> str:
        return "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct"

    def analyze(self, text: str) -> EngineResult:
        try:
            m = get_slm_metrics(text)
        except Exception as e:
            return EngineResult(
                engine_name=self.name,
                score=0.0,
                verdict=score_to_engine_verdict(0.0),
                details=f"Model loading failed: {e}",
                description=self.description,
            )

        if m.get("n_tokens", 0) < 10:
            return EngineResult(
                engine_name=self.name,
                score=0.0,
                verdict=score_to_engine_verdict(0.0),
                details="Text too short for Binoculars analysis (< 10 tokens)",
                description=self.description,
            )

        lang = detect_language(text)
        if lang == "vi":
            score = sigmoid_norm(m["bino_neg"], center=-0.856, scale=0.083)
        else:
            score = sigmoid_norm(m["bino_neg"], center=-0.99, scale=0.055)
        return EngineResult(
            engine_name=self.name,
            score=round(min(max(score, 0.0), 1.0), 3),
            verdict=score_to_engine_verdict(score),
            details=(
                f"Ratio: {m['bino_ratio']:.3f} (PPL={m['ppl']:.2f}, X-PPL={m['xppl']:.2f}, "
                f"Qwen2.5-0.5B zero-shot, {m['n_tokens']} tok)"
            ),
            description=self.description,
        )
