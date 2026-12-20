from app.engines.base import BaseEngine
from app.engines.slm_cache import get_slm_metrics, sigmoid_norm
from app.language import detect_language
from app.schemas import EngineResult, score_to_engine_verdict


class LastdeEngine(BaseEngine):
    @property
    def name(self) -> str:
        return "Lastde++ (Qwen2.5)"

    @property
    def description(self) -> str:
        return "Token log-probability time-series analysis (ICLR 2025) on the shared Qwen2.5-0.5B pass (+0 MB VRAM, 0% Classics FP)"

    @property
    def code(self) -> str:
        return "LD"

    @property
    def engine_type(self) -> str:
        return "statistical"

    @property
    def url(self) -> str:
        return "https://github.com/TrustMedia-zju/Lastde_Detector"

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
                details="Text too short for Lastde++ analysis (< 10 tokens)",
                description=self.description,
            )

        lang = detect_language(text)
        if lang == "vi":
            score = sigmoid_norm(m["lastde"], center=-0.771, scale=0.164)
        else:
            score = sigmoid_norm(m["lastde"], center=-0.90, scale=0.08)
        raw = m["lastde"]
        return EngineResult(
            engine_name=self.name,
            score=round(min(max(score, 0.0), 1.0), 3),
            verdict=score_to_engine_verdict(score),
            details=f"Time-series score={raw:.3f} (Qwen2.5-0.5B zero-shot, shared pass, {m['n_tokens']} tok)",
            description=self.description,
        )
