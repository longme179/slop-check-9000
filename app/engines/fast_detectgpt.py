from app.engines.base import BaseEngine
from app.engines.slm_cache import get_slm_metrics, sigmoid_norm
from app.language import detect_language
from app.schemas import EngineResult, score_to_engine_verdict


class FastDetectGPTEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "Fast-DetectGPT (Qwen2.5)"

    @property
    def description(self) -> str:
        return "Conditional probability curvature (ICLR 2024) on the shared Qwen2.5-0.5B pass (+0 MB VRAM) — cross-model on VI (0.953 AUC), low ESL FP"

    @property
    def code(self) -> str:
        return "FD"

    @property
    def engine_type(self) -> str:
        return "statistical"

    @property
    def url(self) -> str:
        return "https://arxiv.org/abs/2310.05130"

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
                details="Text too short for Fast-DetectGPT analysis (< 10 tokens)",
                description=self.description,
            )

        lang = detect_language(text)
        if lang == "vi":
            # Cross-model curvature (Base observer vs Instruct performer) gives 0.953 VI AUC
            # (+9.3% TPR@2% FPR over self-curvature) on clean Vietnamese prose.
            raw = m["fdgpt_cross"]
            score = sigmoid_norm(raw, center=2.606, scale=1.650)
            mode_lbl = "cross"
        else:
            raw = m["fdgpt_self"]
            score = sigmoid_norm(raw, center=-0.60, scale=1.20)
            mode_lbl = "self"
        return EngineResult(
            engine_name=self.name,
            score=round(min(max(score, 0.0), 1.0), 3),
            verdict=score_to_engine_verdict(score),
            details=f"Curvature z={raw:+.2f} ({mode_lbl}, Qwen2.5-0.5B zero-shot, shared pass, {m['n_tokens']} tok)",
            description=self.description,
        )
