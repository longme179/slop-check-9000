"""Sentence-level & AI-phrase highlighting using already-loaded classifiers.

Auto-routes by document language:
- English/other: batched Gradient DeBERTa + Voi UltraBERT-380M + Vanguard ModernBERT
- Vietnamese: batched Gradient DeBERTa + Multilingual mmBERT ONNX + FAID-v1 + PhoBERT-large VI
Combined with exact character-offset EN/VI phrase spans from Linguistic Markers
and Formulaic Patterns.
"""

from __future__ import annotations

import asyncio
import re
import time

from app.calibration import quick_score
from app.config import SCORE_CLEAN, SCORE_LIKELY_AI, SCORE_LOW_RISK, SCORE_SUSPICIOUS
from app.engines.classifier_faid_vi import ClassifierFaidViEngine
from app.engines.classifier_gradient import ClassifierGradientEngine
from app.engines.classifier_mmbert import ClassifierMmBertEngine
from app.engines.classifier_phobert_vi import ClassifierPhoBertViEngine
from app.engines.classifier_vanguard import ClassifierVanguardEngine
from app.engines.classifier_voi import ClassifierVoiEngine
from app.engines.formulaic import (
    AI_CLOSERS,
    AI_OPENERS,
    FILLER_PATTERNS,
    FormulaicEngine,
)
from app.engines.linguistic import AI_MARKERS, LinguisticEngine
from app.language import (
    detect_language,
    language_override,
    normalize_language_override,
)
from app.writing_coach import (
    EXTRA_FILLER_PATTERNS,
    EXTRA_FLAG_PHRASES,
    build_writing_coach,
    enrich_marker,
    find_structural_flag_spans,
)

MAX_SENTENCES = 80
MIN_SENTENCE_WORDS = 5

_ABBREV_RE = re.compile(
    r"(?:\b(?:mr|mrs|ms|dr|prof|sr|jr|st|vs|etc|fig|vol|no|inc|ltd|corp|dept|gov|gen|col|lt|sgt|capt|rev|est|approx|al)"
    r"|(?:^|[\s(\"])(?:e\.g|i\.e|u\.s|u\.k|u\.n|a\.m|p\.m|ph\.d|b\.a|m\.a)"
    r"|\b[a-z])\.$",
    re.IGNORECASE,
)

# Precompiled phrase detectors (exact character spans on the original string).
_LINGUISTIC_PATTERNS: list[tuple[re.Pattern[str], str, int]] = [
    (
        re.compile(r"\b" + re.escape(phrase) + r"\b", re.IGNORECASE),
        "marker",
        weight,
    )
    for phrase, weight in (*AI_MARKERS, *EXTRA_FLAG_PHRASES)
]
_OPENER_PATTERNS = [re.compile(p, re.IGNORECASE) for p in AI_OPENERS]
_CLOSER_PATTERNS = [re.compile(p, re.IGNORECASE) for p in AI_CLOSERS]
_FILLER_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in (*FILLER_PATTERNS, *EXTRA_FILLER_PATTERNS)
]

_gradient_engine = ClassifierGradientEngine()
_voi_engine = ClassifierVoiEngine()
_vanguard_engine = ClassifierVanguardEngine()
_mmbert_engine = ClassifierMmBertEngine()
_faid_vi_engine = ClassifierFaidViEngine()
_phobert_vi_engine = ClassifierPhoBertViEngine()
_formulaic_engine = FormulaicEngine()
_linguistic_engine = LinguisticEngine()


def score_to_band(score: float) -> str:
    if score <= SCORE_CLEAN:
        return "clean"
    if score <= SCORE_LOW_RISK:
        return "low"
    if score <= SCORE_SUSPICIOUS:
        return "suspicious"
    if score <= SCORE_LIKELY_AI:
        return "likely"
    return "slop"


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text))


def _split_paragraph_sentences(
    text: str, para_start: int, para_end: int, para_idx: int
) -> list[dict]:
    """Split one paragraph slice into sentence dicts with exact offsets in `text`."""
    segment = text[para_start:para_end]
    spans: list[tuple[int, int]] = []
    cur = 0
    n = len(segment)
    i = 0

    while i < n:
        ch = segment[i]
        if ch in ".!?":
            # Consume consecutive punctuation (e.g., "...", "?!") and closing quotes/parens.
            end_punct = i + 1
            while end_punct < n and segment[end_punct] in ".!?":
                end_punct += 1
            while end_punct < n and segment[end_punct] in "\"'”’)]":
                end_punct += 1

            # Check if this punctuation is followed by whitespace or end-of-paragraph.
            if end_punct == n or segment[end_punct].isspace():
                candidate = segment[cur:end_punct].strip()
                # Skip decimal numbers (e.g., "3.14") or known abbreviations ("Dr.", "e.g.").
                is_decimal = (
                    ch == "."
                    and i > 0
                    and segment[i - 1].isdigit()
                    and i + 1 < n
                    and segment[i + 1].isdigit()
                )
                is_abbrev = ch == "." and bool(_ABBREV_RE.search(candidate))
                if not is_decimal and not is_abbrev and candidate:
                    # Trim leading/trailing whitespace within [cur, end_punct]
                    s_off = cur
                    while s_off < end_punct and segment[s_off].isspace():
                        s_off += 1
                    e_off = end_punct
                    while e_off > s_off and segment[e_off - 1].isspace():
                        e_off -= 1
                    if e_off > s_off:
                        spans.append((para_start + s_off, para_start + e_off))
                    cur = end_punct
                    i = end_punct
                    continue
        i += 1

    # Remainder after last sentence-ending punctuation
    rem_s = cur
    while rem_s < n and segment[rem_s].isspace():
        rem_s += 1
    rem_e = n
    while rem_e > rem_s and segment[rem_e - 1].isspace():
        rem_e -= 1
    if rem_e > rem_s:
        spans.append((para_start + rem_s, para_start + rem_e))

    out: list[dict] = []
    for s, e in spans:
        sub = text[s:e]
        wc = _word_count(sub)
        out.append(
            {
                "start": s,
                "end": e,
                "paragraph": para_idx,
                "word_count": wc,
                "too_short": wc < MIN_SENTENCE_WORDS,
            }
        )
    return out


def split_sentences_with_offsets(text: str) -> list[dict]:
    """Split text into sentences preserving exact character offsets and paragraph indices.

    Caps the returned unit count at MAX_SENTENCES by grouping tail sentences within
    the same paragraph so long articles stay fast (<1.5s) while covering 100% of text.
    """
    if not text or not text.strip():
        return []

    # Split on blank lines first; if a single block has multiple explicit newlines
    # (e.g. bullet lists or short paragraphs), split on single newlines too.
    para_matches = [m for m in re.finditer(r"[^\n]+(?:\n(?!\s*\n)[^\n]+)*", text)]
    if len(para_matches) == 1 and "\n" in text.strip():
        para_matches = [m for m in re.finditer(r"[^\n]+", text)]

    sentences: list[dict] = []
    for para_idx, m in enumerate(para_matches):
        sentences.extend(
            _split_paragraph_sentences(text, m.start(), m.end(), para_idx)
        )

    # Cap total units for very long essays by merging consecutive sentences in the same paragraph.
    while len(sentences) > MAX_SENTENCES:
        merged: list[dict] = []
        idx = 0
        while idx < len(sentences):
            cur = sentences[idx]
            if (
                idx + 1 < len(sentences)
                and sentences[idx + 1]["paragraph"] == cur["paragraph"]
            ):
                nxt = sentences[idx + 1]
                sub = text[cur["start"] : nxt["end"]]
                wc = _word_count(sub)
                merged.append(
                    {
                        "start": cur["start"],
                        "end": nxt["end"],
                        "paragraph": cur["paragraph"],
                        "word_count": wc,
                        "too_short": wc < MIN_SENTENCE_WORDS,
                    }
                )
                idx += 2
            else:
                merged.append(cur)
                idx += 1
        if len(merged) == len(sentences):
            # All remaining units sit in separate paragraphs; stop merging to preserve breaks.
            break
        sentences = merged

    for idx, sent in enumerate(sentences):
        sent["index"] = idx
    return sentences


def find_ai_phrase_spans(text: str, include_structural: bool = True) -> list[dict]:
    """Find non-overlapping AI cliché, formulaic, and optional structural flag spans."""
    if not text:
        return []

    # Same-length normalization so curly apostrophes match straight-quote patterns without shifting offsets.
    match_text = text.replace("\u2019", "'").replace("\u2018", "'")
    candidates: list[tuple[int, int, str, int]] = []

    for pat, cat, weight in _LINGUISTIC_PATTERNS:
        for m in pat.finditer(match_text):
            candidates.append((m.start(), m.end(), cat, weight))

    # Openers only at the start of the opening sentence (avoid mid-sentence matches like "trying to").
    opener_limit = min(len(match_text), 220)
    stripped = match_text.lstrip()
    lead = len(match_text) - len(stripped)
    for pat in _OPENER_PATTERNS:
        m = pat.match(stripped, 0, opener_limit)
        if m:
            candidates.append((lead + m.start(), lead + m.end(), "opener", 4))
            break

    closer_start = max(0, len(match_text) - 400)
    for pat in _CLOSER_PATTERNS:
        m = pat.search(match_text, closer_start, len(match_text))
        if m:
            candidates.append((m.start(), m.end(), "closer", 4))
            break

    for pat in _FILLER_PATTERNS:
        for m in pat.finditer(match_text):
            candidates.append((m.start(), m.end(), "filler", 3))

    if include_structural:
        candidates.extend(find_structural_flag_spans(text))

    if not candidates:
        return []

    # Sort by higher priority, then longer span, then earlier offset; greedily keep non-overlapping.
    candidates.sort(key=lambda c: (-c[3], -(c[1] - c[0]), c[0]))
    accepted: list[tuple[int, int, str, int]] = []
    for start, end, cat, weight in candidates:
        if any(not (end <= a_s or start >= a_e) for a_s, a_e, _, _ in accepted):
            continue
        accepted.append((start, end, cat, weight))

    accepted.sort(key=lambda c: c[0])
    return [
        {
            "start": s,
            "end": e,
            "text": text[s:e],
            "category": cat,
            **enrich_marker(text[s:e], cat, weight),
        }
        for s, e, cat, weight in accepted
    ]


def _context_window_text(text: str, sentences: list[dict], idx: int) -> str:
    """Build a 3-sentence context window (prev + curr + next) inside the same paragraph."""
    cur = sentences[idx]
    para = cur["paragraph"]
    parts = []
    if idx > 0 and sentences[idx - 1]["paragraph"] == para:
        parts.append(text[sentences[idx - 1]["start"] : sentences[idx - 1]["end"]])
    parts.append(text[cur["start"] : cur["end"]])
    if idx + 1 < len(sentences) and sentences[idx + 1]["paragraph"] == para:
        parts.append(text[sentences[idx + 1]["start"] : sentences[idx + 1]["end"]])
    return " ".join(parts)


def _highlight_analyze_sync(
    text: str,
    overall_score: float | None = None,
    engine_scores: dict[str, float] | None = None,
    lang_override: str | None = None,
) -> dict:
    start_time = time.perf_counter()
    forced_lang = normalize_language_override(lang_override)
    with language_override(forced_lang):
        lang = detect_language(text)
        sentences = split_sentences_with_offsets(text)
        if not sentences:
            return {
                "language": lang,
                "sentences": [],
                "flagged_keywords": [],
                "coaching": {
                    "status": "clean",
                    "language": lang,
                    "priority_sentences": [],
                    "tips": [],
                    "metrics": {},
                },
                "summary": {
                    "total": 0,
                    "scored": 0,
                    "ai_sentences": 0,
                    "suspicious_sentences": 0,
                    "flagged_phrases": 0,
                },
                "elapsed_ms": 0.0,
            }

        all_markers = find_ai_phrase_spans(text)

        # Collect deduplicated texts for single batched GPU passes (sentence + 3-sentence context).
        unique_texts: dict[str, int] = {}
        sent_keys: list[str | None] = []
        ctx_keys: list[str | None] = []

        for i, s in enumerate(sentences):
            if s["too_short"]:
                sent_keys.append(None)
                ctx_keys.append(None)
                continue
            s_txt = text[s["start"] : s["end"]]
            c_txt = _context_window_text(text, sentences, i)
            if s_txt not in unique_texts:
                unique_texts[s_txt] = len(unique_texts)
            if c_txt not in unique_texts:
                unique_texts[c_txt] = len(unique_texts)
            sent_keys.append(s_txt)
            ctx_keys.append(c_txt)

        batch_list = list(unique_texts.keys())
        is_vi = lang == "vi"
        grad_scores = _gradient_engine.analyze_batch(batch_list) if batch_list else []
        vang_scores: list[float] = []
        faid_scores: list[float] = []
        phobert_scores: list[float] = []
        if is_vi:
            second_scores = _mmbert_engine.analyze_batch(batch_list) if batch_list else []
            faid_scores = _faid_vi_engine.analyze_batch(batch_list) if batch_list else []
            phobert_scores = (
                _phobert_vi_engine.analyze_batch(batch_list) if batch_list else []
            )
            second_engine_key = "classifier_mmbert"
            second_signal_key = "mmbert"
        else:
            second_scores = _voi_engine.analyze_batch(batch_list) if batch_list else []
            vang_scores = _vanguard_engine.analyze_batch(batch_list) if batch_list else []
            second_engine_key = "classifier_voi"
            second_signal_key = "voi"

        results: list[dict] = []
        scored_count = 0
        ai_count = 0
        suspicious_count = 0

        for i, s in enumerate(sentences):
            s_start, s_end = s["start"], s["end"]
            sent_markers = [
                {
                    "start": max(m["start"], s_start) - s_start,
                    "end": min(m["end"], s_end) - s_start,
                    "text": text[max(m["start"], s_start) : min(m["end"], s_end)],
                    "category": m["category"],
                    "severity": m["severity"],
                    "reason": m["reason"],
                    "suggestions": m["suggestions"],
                }
                for m in all_markers
                if m["end"] > s_start and m["start"] < s_end
            ]

            if s["too_short"] or sent_keys[i] is None or ctx_keys[i] is None:
                results.append(
                    {
                        **s,
                        "score": None,
                        "band": "clean",
                        "signals": {},
                        "markers": sent_markers,
                    }
                )
                continue

            s_idx = unique_texts[sent_keys[i]]
            c_idx = unique_texts[ctx_keys[i]]
            ctx_text = ctx_keys[i]

            # Adaptive length blending: short sentences lean on 3-sentence context;
            # longer sentences lean on the sentence itself.
            alpha = min(max((s["word_count"] - 6) / 24.0, 0.25), 0.70)
            g_prob = alpha * grad_scores[s_idx] + (1.0 - alpha) * grad_scores[c_idx]
            s2_prob = alpha * second_scores[s_idx] + (1.0 - alpha) * second_scores[c_idx]
            form_score = _formulaic_engine.analyze(ctx_text).score
            ling_score = _linguistic_engine.analyze(ctx_text).score if is_vi else 0.0

            q_inputs = {
                "classifier_gradient": g_prob,
                second_engine_key: s2_prob,
                "formulaic": form_score,
                "linguistic": ling_score,
            }
            sig_out = {
                "gradient": round(g_prob * 100, 1),
                second_signal_key: round(s2_prob * 100, 1),
            }
            if is_vi:
                if faid_scores:
                    f_prob = alpha * faid_scores[s_idx] + (1.0 - alpha) * faid_scores[c_idx]
                    q_inputs["classifier_faid_vi"] = f_prob
                    sig_out["faid"] = round(f_prob * 100, 1)
                if phobert_scores:
                    p_prob = (
                        alpha * phobert_scores[s_idx] + (1.0 - alpha) * phobert_scores[c_idx]
                    )
                    q_inputs["classifier_phobert_vi"] = p_prob
                    sig_out["phobert"] = round(p_prob * 100, 1)
            elif vang_scores:
                v_prob = alpha * vang_scores[s_idx] + (1.0 - alpha) * vang_scores[c_idx]
                q_inputs["classifier_vanguard"] = v_prob
                sig_out["vanguard"] = round(v_prob * 100, 1)

            cal_score, _ = quick_score(q_inputs, ctx_text, lang=lang)
            band = score_to_band(cal_score)
            scored_count += 1
            if cal_score > SCORE_SUSPICIOUS:
                ai_count += 1
            elif cal_score > SCORE_LOW_RISK:
                suspicious_count += 1

            results.append(
                {
                    **s,
                    "score": cal_score,
                    "band": band,
                    "signals": sig_out,
                    "markers": sent_markers,
                }
            )

        flagged_keywords, coaching = build_writing_coach(
            text=text,
            lang=lang,
            sentences=results,
            all_markers=all_markers,
            overall_score=overall_score,
            engine_scores=engine_scores,
        )
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 1)
        return {
            "language": lang,
            "sentences": results,
            "flagged_keywords": flagged_keywords,
            "coaching": coaching,
            "summary": {
                "total": len(results),
                "scored": scored_count,
                "ai_sentences": ai_count,
                "suspicious_sentences": suspicious_count,
                "flagged_phrases": len(all_markers),
            },
            "elapsed_ms": elapsed_ms,
        }


async def highlight_analyze(
    text: str,
    overall_score: float | None = None,
    engine_scores: dict[str, float] | None = None,
    lang_override: str | None = None,
) -> dict:
    """Async wrapper for sentence-level & phrase-level AI highlighting."""
    return await asyncio.to_thread(
        _highlight_analyze_sync, text, overall_score, engine_scores, lang_override
    )
