"""AI keyword flagging, replacement suggestions, and personalized writing coach.

Runs 100% locally with zero extra VRAM or model calls. Extends the highlight
layer only — never alters detector weights or calibrated scores.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter

from app.config import SCORE_LOW_RISK, SCORE_SUSPICIOUS

# High-precision extra phrases for UI flagging & editing only (keeps LinguisticEngine calibration intact).
EXTRA_FLAG_PHRASES: list[tuple[str, int]] = [
    # English 2024-2026 LLM clichés
    ("delving into", 3),
    ("vibrant tapestry", 3),
    ("beacon of", 3),
    ("unlock the full potential", 3),
    ("unlock your full potential", 3),
    ("meticulously", 2),
    ("meticulous", 2),
    ("shed light on", 2),
    ("ever-changing", 2),
    ("tailored to", 2),
    ("seamlessly integrate", 2),
    ("pivotal role", 2),
    ("paramount", 2),
    ("myriad", 2),
    ("fast-paced", 2),
    ("strategic imperative", 3),
    ("game changer", 2),
    ("thought leader", 2),
    ("delves", 3),
    ("fosters", 2),
    ("leverages", 2),
    ("navigates", 2),
    ("enhances", 1),
    ("empowers", 1),
    ("streamlines", 1),
    ("optimizes", 1),
    ("elevates", 1),
    # Vietnamese Gemini / ChatGPT clichés
    ("trong bối cảnh hiện nay", 3),
    ("có thể thấy rằng", 2),
    ("qua đó cho thấy", 2),
    ("từ đó góp phần", 2),
    ("đồng thời tạo tiền đề", 3),
    ("yếu tố không thể thiếu", 3),
    ("đáp ứng nhu cầu ngày càng cao", 3),
    ("giải pháp tối ưu", 2),
    ("cung cấp cơ sở thực tiễn", 2),
    ("thúc đẩy sự phát triển", 2),
    ("nâng cao chất lượng", 2),
    ("một cách rõ rệt", 2),
    ("một cách đáng kể", 2),
    ("nhìn từ góc độ", 2),
    ("tầm quan trọng của việc", 2),
    ("bên cạnh đó", 1),
    ("hơn thế nữa", 1),
    ("không những thế", 1),
    ("xét về mặt", 1),
    ("mang tính chất", 1),
    ("ưu tiên nguồn lực", 2),
]

# Contrastive LLM filler patterns ("it's not just X; it's Y" / "not merely X, but Y")
EXTRA_FILLER_PATTERNS: list[str] = [
    r"it(?:'?s| is) not just\b.{2,60}[;,]\s*it(?:'?s| is)\b",
    r"not merely\b.{2,60}\bbut\b",
    r"không đơn thuần\b.{2,70}\bmà còn\b",
]

# Specific replacement suggestions (in the same language as the phrase) + Vietnamese reason.
# An empty string "" inside suggestions means "remove this cliché/padding".
PHRASE_SUGGESTIONS: dict[str, tuple[list[str], str]] = {
    # English Tier 1-3
    "delve": (["explore", "look into", "examine"], "Từ khóa AI kinh điển, rất dễ bị gắn cờ"),
    "delves": (["explores", "looks into", "examines"], "Từ khóa AI kinh điển, rất dễ bị gắn cờ"),
    "delving into": (["looking into", "examining"], "Cụm từ AI rất hay lạm dụng"),
    "tapestry": (["mix", "blend", "range"], "Ẩn dụ sáo rỗng đặc trưng của LLM"),
    "vibrant tapestry": (["diverse mix", "rich blend"], "Ẩn dụ sáo rỗng đặc trưng của LLM"),
    "multifaceted": (["complex", "varied"], "Tính từ trừu tượng AI hay lặp"),
    "ever-evolving": (["changing", "shifting"], "Tính từ sáo rỗng AI hay dùng ở mở/kết bài"),
    "ever-changing": (["changing", "shifting"], "Tính từ sáo rỗng AI hay dùng"),
    "fast-paced": (["busy", "rapid"], "Cụm mở bài sáo rỗng AI hay dùng"),
    "thought-provoking": (["interesting", "challenging"], "Tính từ đánh giá chung chung kiểu AI"),
    "beacon of": (["example of", "sign of"], "Ẩn dụ sáo rỗng kiểu AI"),
    "in today's digital age": ([""], "Cụm mở bài rập khuôn — nên xóa và vào thẳng chủ đề"),
    "in today's rapidly evolving": ([""], "Cụm mở bài rập khuôn — nên xóa và vào thẳng ý chính"),
    "let's dive in": ([""], "Câu dẫn sáo rỗng — nên xóa, vào thẳng nội dung"),
    "it's important to note": ([""], "Cụm rào đón thừa — xóa và nêu thẳng ý"),
    "it's worth noting": ([""], "Cụm rào đón thừa — xóa và nêu thẳng ý"),
    "it is important to": ([""], "Cụm rào đón dài dòng — nên viết trực tiếp hơn"),
    "it is crucial": (["we need", "it matters"], "Nhấn mạnh khuôn mẫu kiểu AI"),
    "it is essential": (["we need", "it matters"], "Nhấn mạnh khuôn mẫu kiểu AI"),
    "landscape": (["field", "market", "industry"], "Danh từ trừu tượng AI rất hay dùng"),
    "navigate": (["handle", "work through", "deal with"], "Động từ ẩn dụ AI hay lạm dụng"),
    "navigates": (["handles", "works through", "deals with"], "Động từ ẩn dụ AI hay lạm dụng"),
    "leverage": (["use", "apply"], "Từ ngữ kiểu báo cáo AI hay lặp"),
    "leverages": (["uses", "applies"], "Từ ngữ kiểu báo cáo AI hay lặp"),
    "foster": (["build", "encourage", "support"], "Động từ khuôn mẫu AI hay dùng"),
    "fosters": (["builds", "encourages", "supports"], "Động từ khuôn mẫu AI hay dùng"),
    "pivotal": (["key", "central", "major"], "Tính từ cường điệu AI hay dùng"),
    "pivotal role": (["key role", "major part"], "Cụm nhấn mạnh khuôn mẫu kiểu AI"),
    "nuanced": (["subtle", "detailed"], "Tính từ trừu tượng AI hay lặp"),
    "robust": (["strong", "reliable", "solid"], "Tính từ sáo rỗng AI hay dùng"),
    "holistic": (["complete", "broad", "overall"], "Từ buzzword AI rất hay dùng"),
    "synergy": (["teamwork", "combined effect"], "Từ buzzword rỗng nghĩa"),
    "paradigm": (["model", "approach"], "Từ học thuật khuôn mẫu AI hay dùng"),
    "encompass": (["include", "cover"], "Động từ trang trọng quá mức kiểu AI"),
    "intricate": (["detailed", "complex"], "Tính từ AI hay lạm dụng"),
    "comprehensive": (["full", "thorough", "complete"], "Tính từ AI hay dùng quá nhiều"),
    "underscores": (["shows", "highlights"], "Động từ nối sáo rỗng kiểu AI"),
    "underscore": (["show", "highlight"], "Động từ nối sáo rỗng kiểu AI"),
    "realm": (["area", "field"], "Danh từ văn vẻ kiểu AI"),
    "in the realm of": (["in", "within"], "Cụm dẫn dài dòng kiểu AI"),
    "cornerstone": (["foundation", "basis"], "Ẩn dụ AI hay lặp"),
    "underpinning": (["supporting", "behind"], "Từ nối học thuật kiểu AI"),
    "facilitating": (["helping", "enabling"], "Từ trang trọng quá mức"),
    "harnessing": (["using", "applying"], "Động từ cường điệu AI hay dùng"),
    "spearheading": (["leading", "running"], "Động từ cường điệu kiểu AI"),
    "revolutionize": (["transform", "reshape", "change"], "Động từ phóng đại đặc trưng AI"),
    "groundbreaking": (["new", "original", "major"], "Tính từ phóng đại kiểu AI"),
    "cutting-edge": (["modern", "latest", "advanced"], "Cụm buzzword AI hay lặp"),
    "game-changer": (["major shift", "big change"], "Cụm cường điệu kiểu AI"),
    "game changer": (["major shift", "big change"], "Cụm cường điệu kiểu AI"),
    "deep dive": (["closer look", "detailed look"], "Cụm sáo rỗng AI hay dùng"),
    "at the forefront": (["leading", "ahead in"], "Cụm khuôn mẫu AI hay lặp"),
    "at its core": (["basically", "at root"], "Cụm chuyển ý kiểu AI"),
    "plays a crucial role": (["matters greatly", "is central"], "Cụm nhấn mạnh rập khuôn"),
    "serves as a testament": (["shows", "proves"], "Cụm văn vẻ đặc trưng ChatGPT"),
    "is a testament to": (["shows", "reflects"], "Cụm văn vẻ đặc trưng ChatGPT"),
    "a myriad of": (["many", "various"], "Cụm văn vẻ AI rất hay dùng"),
    "myriad": (["many", "countless"], "Từ văn vẻ AI hay dùng"),
    "plethora": (["many", "plenty of"], "Từ văn vẻ AI hay dùng"),
    "paramount": (["essential", "top priority"], "Tính từ cường điệu AI hay dùng"),
    "meticulous": (["careful", "thorough"], "Tính từ AI hay dùng"),
    "meticulously": (["carefully", "closely"], "Trạng từ AI hay dùng"),
    "shed light on": (["explain", "clarify"], "Cụm ẩn dụ AI hay lặp"),
    "tailored to": (["built for", "suited to"], "Cụm quảng cáo kiểu AI"),
    "seamlessly integrate": (["fit smoothly", "work together"], "Cụm quảng cáo kiểu AI"),
    "unlock the full potential": (["get the most out of", "make full use of"], "Cụm kêu gọi sáo rỗng của AI"),
    "unlock your full potential": (["get the most out of", "improve"], "Cụm kêu gọi sáo rỗng của AI"),
    "strategic imperative": (["top priority", "must-have"], "Cụm trang trọng quá mức kiểu AI"),
    "crucial": (["key", "important"], "Tính từ nhấn mạnh AI lặp nhiều"),
    "enhance": (["improve", "boost"], "Động từ khuôn mẫu AI hay dùng"),
    "enhances": (["improves", "boosts"], "Động từ khuôn mẫu AI hay dùng"),
    "streamline": (["simplify", "speed up"], "Động từ kiểu báo cáo AI"),
    "streamlines": (["simplifies", "speeds up"], "Động từ kiểu báo cáo AI"),
    "optimize": (["improve", "tune"], "Động từ AI hay lạm dụng"),
    "optimizes": (["improves", "tunes"], "Động từ AI hay lạm dụng"),
    "elevate": (["raise", "improve"], "Động từ cường điệu AI hay dùng"),
    "elevates": (["raises", "improves"], "Động từ cường điệu AI hay dùng"),
    "empower": (["help", "enable"], "Động từ buzzword AI hay lặp"),
    "empowers": (["helps", "enables"], "Động từ buzzword AI hay lặp"),
    "seamless": (["smooth", "easy"], "Tính từ quảng cáo AI hay dùng"),
    "seamlessly": (["smoothly", "easily"], "Trạng từ AI rất hay lặp"),
    "furthermore": (["also", "in addition"], "Từ nối học thuật AI hay lặp đầu câu"),
    "moreover": (["also", "besides"], "Từ nối học thuật AI hay lặp đầu câu"),
    "consequently": (["so", "as a result"], "Từ nối khuôn mẫu AI"),
    "nevertheless": (["still", "even so"], "Từ nối trang trọng quá mức"),
    "in conclusion": ([""], "Cụm kết bài rập khuôn — nên kết trực tiếp"),
    "ultimately": (["in the end", ""], "Trạng từ tổng kết AI rất hay dùng"),
    "in essence": (["basically", ""], "Cụm tóm gọn kiểu AI"),
    "that being said": (["still", "however"], "Cụm chuyển ý đệm thừa"),
    "having said that": (["still", "even so"], "Cụm chuyển ý đệm thừa"),
    "with that in mind": (["so", "given this"], "Cụm chuyển ý đệm thừa"),
    "when it comes to": (["for", "with"], "Cụm mở ý sáo rỗng AI hay dùng"),
    "it goes without saying": ([""], "Cụm đệm dư thừa — nên xóa"),
    "needless to say": ([""], "Cụm đệm dư thừa — nên xóa"),
    "at the end of the day": (["in the end", ""], "Cụm kết sáo rỗng"),
    "bolster": (["support", "strengthen"], "Động từ AI hay dùng"),
    "catalyst": (["driver", "spark"], "Danh từ ẩn dụ AI hay dùng"),
    "testament": (["proof", "sign"], "Danh từ văn vẻ kiểu AI"),
    "arguably": (["perhaps", ""], "Trạng từ rào đón AI hay dùng"),
    "notably": (["in particular", ""], "Trạng từ nối AI hay lặp"),
    # Vietnamese clichés
    "trong kỷ nguyên số": ([""], "Cụm mở bài AI cực phổ biến — nên xóa và vào thẳng chủ đề"),
    "trong thời đại số": ([""], "Cụm mở bài AI phổ biến — nên xóa hoặc nêu mốc thời gian cụ thể"),
    "trong thế giới hiện đại": ([""], "Cụm mở bài chung chung kiểu AI — nên xóa"),
    "trong xã hội hiện đại": ([""], "Cụm mở bài chung chung kiểu AI — nên xóa"),
    "trong bối cảnh hiện nay": ([""], "Cụm mở bài rập khuôn — nên nêu thẳng hoàn cảnh cụ thể"),
    "đóng vai trò then chốt": (["rất quan trọng", "mang tính quyết định"], "Cụm nhấn mạnh AI tiếng Việt hay lặp"),
    "đóng vai trò quan trọng": (["rất cần thiết", "ảnh hưởng trực tiếp"], "Cụm khuôn mẫu xuất hiện dày ở văn AI"),
    "không thể phủ nhận": (["rõ ràng là", ""], "Cụm rào đón sáo rỗng — nêu thẳng luận điểm sẽ tự nhiên hơn"),
    "điều quan trọng cần lưu ý": (["cần chú ý là", ""], "Cụm dẫn dài dòng dịch sát từ tiếng Anh AI"),
    "cần lưu ý rằng": (["chú ý là", ""], "Cụm đệm kiểu AI — có thể bỏ để câu gọn hơn"),
    "một bức tranh toàn cảnh": (["cái nhìn tổng quát", "tổng thể"], "Ẩn dụ dịch máy đặc trưng của LLM"),
    "một cách toàn diện": (["đầy đủ", "kỹ lưỡng"], "Trạng ngữ chung chung — nên nêu cụ thể khía cạnh nào"),
    "một cách hiệu quả": (["tốt hơn", "hiệu quả"], "Trạng ngữ đệm AI tiếng Việt hay lặp"),
    "một cách rõ rệt": (["rõ ràng", "rõ"], "Trạng ngữ đệm AI hay lặp"),
    "một cách đáng kể": (["nhiều", "rõ rệt"], "Trạng ngữ đệm AI hay lặp"),
    "mang lại nhiều lợi ích": (["giúp ích nhiều", "có lợi cho"], "Cụm khái quát chung chung — nên nêu rõ lợi ích gì"),
    "mở ra nhiều cơ hội": (["tạo thêm cơ hội", "giúp mở rộng"], "Cụm sáo rỗng AI hay dùng ở kết bài"),
    "đa dạng và phong phú": (["phong phú", "nhiều lựa chọn"], "Cặp từ láy/đồng nghĩa dư thừa AI hay ghép"),
    "hãy cùng khám phá": ([""], "Câu dẫn sáo rỗng kiểu blog AI — nên xóa"),
    "hãy cùng tìm hiểu": ([""], "Câu dẫn sáo rỗng kiểu blog AI — nên xóa"),
    "đi sâu vào": (["xem kỹ", "phân tích"], "Dịch sát từ 'delve into' của AI"),
    "tối ưu hóa": (["cải thiện", "tối ưu"], "Từ kỹ thuật AI hay lạm dụng trong văn xuôi"),
    "góp phần không nhỏ": (["góp phần", "giúp"], "Cụm văn mẫu AI hay lặp"),
    "như đã đề cập": (["như trên", ""], "Cụm nối kiểu báo cáo rập khuôn"),
    "có thể thấy rằng": (["", "rõ ràng là"], "Cụm rào đón dư thừa — xóa đi câu sẽ chắc hơn"),
    "qua đó cho thấy": (["điều này cho thấy", "nhờ đó"], "Cụm nối khuôn mẫu trong văn học thuật AI"),
    "từ đó góp phần": (["nhờ vậy", "giúp"], "Cụm nối nhân quả AI rất hay lặp cuối đoạn"),
    "đồng thời tạo tiền đề": (["và mở đường", "giúp chuẩn bị"], "Cụm văn mẫu báo cáo AI"),
    "yếu tố không thể thiếu": (["phần quan trọng", "điều kiện cần"], "Cụm nhấn mạnh khuôn mẫu AI"),
    "đáp ứng nhu cầu ngày càng cao": (["phục vụ tốt hơn", "đáp ứng nhu cầu thực tế"], "Cụm khẩu hiệu AI rất hay viết"),
    "giải pháp tối ưu": (["cách làm hiệu quả", "lựa chọn phù hợp"], "Cụm cường điệu AI hay lặp"),
    "cung cấp cơ sở thực tiễn": (["làm căn cứ thực tế", "giúp định hướng"], "Cụm kết bài học thuật AI hay dùng"),
    "thúc đẩy sự phát triển": (["giúp phát triển", "tạo đà cho"], "Cụm danh từ hóa kiểu AI"),
    "nâng cao chất lượng": (["cải thiện chất lượng", "làm tốt hơn"], "Cụm khuôn mẫu lặp nhiều trong văn AI"),
    "nhìn từ góc độ": (["xét về", "ở góc nhìn"], "Cụm dẫn dài dòng"),
    "tầm quan trọng của việc": (["việc", ""], "Cụm danh từ hóa dư thừa"),
    "bên cạnh đó": (["ngoài ra", "thêm vào đó"], "Từ nối đầu câu AI hay lặp liên tiếp"),
    "hơn thế nữa": (["ngoài ra", "chưa kể"], "Từ nối đầu câu AI hay lặp"),
    "không những thế": (["thêm nữa", "ngoài ra"], "Từ nối đầu câu AI hay lặp"),
    "xét về mặt": (["về", "về phía"], "Cụm dẫn dài dòng"),
    "mang tính chất": (["có tính", "mang tính"], "Cụm đệm rườm rà"),
    "ưu tiên nguồn lực": (["tập trung đầu tư", "dồn sức"], "Cụm văn phong báo cáo AI"),
}

_CATEGORY_FALLBACK: dict[str, tuple[list[str], str]] = {
    "opener": ([""], "Cụm mở bài rập khuôn của AI — nên lược bỏ để vào thẳng chủ đề"),
    "closer": ([""], "Cụm kết bài rập khuôn của AI — nên kết ngắn gọn bằng nhận định thật"),
    "filler": ([], "Cấu trúc câu đệm đặc trưng AI — nên viết lại ngắn và trực tiếp hơn"),
    "marker": ([], "Từ/cụm từ xuất hiện với tần suất cao trong văn bản AI"),
    "em_dash": ([", ", " — ", ". "], "Dấu gạch ngang dài không khoảng trắng lặp nhiều — đặc trưng ChatGPT"),
    "colon_def": ([], "Lặp kiểu liệt kê 'Khái niệm: Giải thích' — nên chuyển sang câu văn xuôi tự nhiên"),
}

_EM_DASH_RE = re.compile(r"(?<=\w)—(?=\w)")
_COLON_DEF_RE = re.compile(
    r"\b[A-ZÀ-ÝĐ][^\W\d_]+(?:\s[^\W\d_]+){0,3}:(?=\s[A-ZÀ-ÝĐ])"
)


def weight_to_severity(category: str, weight: int) -> str:
    if category in ("opener", "closer") or weight >= 3:
        return "high"
    if category in ("filler", "colon_def") or weight == 2:
        return "medium"
    return "low"


def enrich_marker(text_slice: str, category: str, weight: int) -> dict:
    """Attach severity, Vietnamese reason, and concrete replacement suggestions."""
    norm = re.sub(r"\s+", " ", text_slice.strip().lower())
    entry = PHRASE_SUGGESTIONS.get(norm)
    if entry is None and category == "em_dash":
        entry = _CATEGORY_FALLBACK["em_dash"]
    if entry is None:
        entry = _CATEGORY_FALLBACK.get(category, ([], "Tín hiệu văn phong AI"))
    suggestions, reason = entry
    return {
        "severity": weight_to_severity(category, weight),
        "reason": reason,
        "suggestions": list(suggestions),
    }


def find_structural_flag_spans(text: str) -> list[tuple[int, int, str, int]]:
    """Return inline structural flag spans when patterns repeat (>= 2 times)."""
    out: list[tuple[int, int, str, int]] = []
    em_matches = list(_EM_DASH_RE.finditer(text))
    if len(em_matches) >= 2:
        for m in em_matches:
            out.append((m.start(), m.end(), "em_dash", 1))

    colon_matches = list(_COLON_DEF_RE.finditer(text))
    if len(colon_matches) >= 2:
        for m in colon_matches:
            out.append((m.start(), m.end(), "colon_def", 2))
    return out


def _structural_metrics(text: str) -> dict:
    word_count = max(len(text.split()), 1)
    em_dashes = len(_EM_DASH_RE.findall(text))
    colon_defs = len(_COLON_DEF_RE.findall(text))
    colon_per_1k = (text.count(":") / word_count) * 1000.0

    raw_sents = [
        s.strip()
        for s in re.split(r"[.!?]+", text)
        if len(s.strip().split()) >= 3
    ]
    if len(raw_sents) >= 4:
        lengths = [len(s.split()) for s in raw_sents]
        sent_mean = statistics.mean(lengths)
        sent_cv = statistics.stdev(lengths) / sent_mean if sent_mean > 0 else 1.0
    else:
        sent_mean = 0.0
        sent_cv = None

    paras = [p.strip() for p in text.split("\n\n") if len(p.strip().split()) >= 5]
    if len(paras) >= 3:
        p_lens = [len(p.split()) for p in paras]
        p_mean = statistics.mean(p_lens)
        para_cv = statistics.stdev(p_lens) / p_mean if p_mean > 0 else 1.0
    else:
        para_cv = None

    lines = text.split("\n")
    heading_lists = 0
    i = 0
    while i < len(lines) - 1:
        line = lines[i].strip()
        if (
            line
            and len(line) < 60
            and not line.endswith(".")
            and not re.match(r"\s*[-•*]\s", line)
        ):
            j = i + 1
            bullets = 0
            while j < len(lines) and re.match(r"\s*[-•*]\s", lines[j].strip()):
                bullets += 1
                j += 1
            if bullets >= 2:
                heading_lists += 1
                i = j
                continue
        i += 1

    starters = []
    for s in raw_sents:
        w = re.match(r"[^\W\d_]+", s)
        if w:
            starters.append(w.group().lower())
    starter_repeat = 0.0
    if len(starters) >= 5:
        counts = Counter(starters)
        starter_repeat = sum(c for c in counts.values() if c > 1) / len(starters)

    return {
        "word_count": word_count,
        "em_dashes": em_dashes,
        "colon_defs": colon_defs,
        "colon_per_1k": round(colon_per_1k, 1),
        "sentence_mean": round(sent_mean, 1),
        "sentence_cv": round(sent_cv, 2) if sent_cv is not None else None,
        "paragraph_cv": round(para_cv, 2) if para_cv is not None else None,
        "heading_lists": heading_lists,
        "starter_repeat": round(starter_repeat, 2),
    }


def _group_flagged_keywords(
    all_markers: list[dict], sentences: list[dict]
) -> list[dict]:
    """Group phrase spans for the summary bar and 1-click editor."""
    sev_rank = {"high": 0, "medium": 1, "low": 2}
    groups: dict[tuple[str, str], dict] = {}

    for m in all_markers:
        cat = m["category"]
        raw = m["text"]
        key = "—" if cat == "em_dash" else re.sub(r"\s+", " ", raw.strip().lower())
        gkey = (cat, key)
        sent_idx = next(
            (
                s["index"]
                for s in sentences
                if m["end"] > s["start"] and m["start"] < s["end"]
            ),
            0,
        )
        if gkey not in groups:
            groups[gkey] = {
                "key": key,
                "label": "em-dash (—)" if cat == "em_dash" else raw.strip(),
                "category": cat,
                "severity": m.get("severity", "medium"),
                "count": 0,
                "reason": m.get("reason", ""),
                "suggestions": m.get("suggestions", []),
                "can_replace": bool(m.get("suggestions")) and cat != "colon_def",
                "offsets": [],
                "sentence_indices": [],
            }
        g = groups[gkey]
        g["count"] += 1
        g["offsets"].append([m["start"], m["end"]])
        if sent_idx not in g["sentence_indices"]:
            g["sentence_indices"].append(sent_idx)

    items = list(groups.values())
    items.sort(
        key=lambda g: (
            sev_rank.get(g["severity"], 2),
            -g["count"],
            g["offsets"][0][0],
        )
    )
    return items


def build_writing_coach(
    text: str,
    lang: str,
    sentences: list[dict],
    all_markers: list[dict],
    overall_score: float | None = None,
    engine_scores: dict[str, float] | None = None,
) -> tuple[list[dict], dict]:
    """Generate grouped flagged keywords and actionable AI-reduction coaching."""
    flagged_keywords = _group_flagged_keywords(all_markers, sentences)
    metrics = _structural_metrics(text)

    scored_sents = [s for s in sentences if not s.get("too_short") and s.get("score") is not None]
    avg_sent_score = (
        sum(s["score"] for s in scored_sents) / len(scored_sents) if scored_sents else 0.0
    )
    effective_score = overall_score if overall_score is not None else avg_sent_score

    # Top priority sentences to rewrite
    high_sents = [s for s in scored_sents if s["score"] >= SCORE_SUSPICIOUS]
    if not high_sents:
        high_sents = [s for s in scored_sents if s["score"] >= SCORE_LOW_RISK]
    high_sents.sort(key=lambda s: -s["score"])

    priority_sentences: list[dict] = []
    for s in high_sents[:5]:
        raw = text[s["start"] : s["end"]].strip()
        preview = raw if len(raw) <= 130 else raw[:127].rstrip() + "…"
        reasons: list[str] = []
        if s.get("markers"):
            reasons.append(f"dính {len(s['markers'])} cụm/từ khóa AI")
        if s["word_count"] >= 30:
            reasons.append(f"câu dài ({s['word_count']} từ) — nên tách thành 2 câu ngắn")
        if not reasons:
            reasons.append("ngữ điệu & xác suất chọn từ rất giống văn bản AI")
        priority_sentences.append(
            {
                "index": s["index"],
                "score": round(s["score"], 1),
                "band": s["band"],
                "word_count": s["word_count"],
                "preview": preview,
                "reason": "; ".join(reasons),
            }
        )

    tips: list[dict] = []
    # 1. Priority sentences tip
    if priority_sentences:
        ai_n = sum(1 for s in scored_sents if s["score"] >= SCORE_SUSPICIOUS)
        if ai_n > 0:
            tips.append(
                {
                    "id": "rewrite_top_sentences",
                    "priority": "high",
                    "title": f"Ưu tiên viết lại {ai_n} câu có điểm AI cao nhất (>= 55)",
                    "detail": (
                        "Thay vì sửa dàn trải cả bài, hãy bấm vào danh sách câu ưu tiên bên dưới "
                        "để diễn đạt lại bằng giọng của bạn: rút gọn mệnh đề dài, đổi trật tự ý, "
                        "và bổ sung chi tiết/số liệu hoặc ví dụ thực tế."
                    ),
                }
            )

    # 2. Flagged keywords / clichés tip
    phrase_hits = [m for m in all_markers if m["category"] in ("opener", "closer", "filler", "marker")]
    if phrase_hits:
        has_frame = any(m["category"] in ("opener", "closer") for m in phrase_hits)
        frame_note = " (bao gồm cụm mở/kết bài rập khuôn — nên xóa hẳn để vào thẳng ý chính)" if has_frame else ""
        tips.append(
            {
                "id": "replace_ai_keywords",
                "priority": "high" if len(phrase_hits) >= 3 or has_frame else "medium",
                "title": f"Xử lý {len(phrase_hits)} từ khóa & cụm từ AI bị gắn cờ",
                "detail": (
                    f"Bài chứa {len(phrase_hits)} cụm sáo rỗng/cụm đệm được tô nổi ở trên{frame_note}. "
                    "Bấm vào từng từ khóa hoặc mở tab 'Sửa & Quét lại' để thay nhanh bằng diễn đạt tự nhiên."
                ),
            }
        )

    # 3. Structural & burstiness tips (only when actually triggered)
    if metrics["sentence_cv"] is not None and metrics["sentence_cv"] < 0.35:
        tips.append(
            {
                "id": "vary_sentence_length",
                "priority": "medium",
                "title": f"Phá nhịp câu quá đều (độ lệch CV = {metrics['sentence_cv']:.2f}, TB {metrics['sentence_mean']:.0f} từ/câu)",
                "detail": (
                    "AI thường viết các câu dài gần bằng nhau. Hãy xen kẽ vài câu ngắn gọn 6–10 từ "
                    "với câu giải thích dài hơn để tăng độ biến thiên nhịp điệu (burstiness)."
                ),
            }
        )

    if metrics["paragraph_cv"] is not None and metrics["paragraph_cv"] < 0.25:
        tips.append(
            {
                "id": "vary_paragraphs",
                "priority": "low",
                "title": f"Các đoạn văn dài khá đều nhau (CV = {metrics['paragraph_cv']:.2f})",
                "detail": "Hãy gộp ý liên quan hoặc tách một đoạn nhấn mạnh ngắn 1–2 câu thay vì chia đều tăm tắp.",
            }
        )

    if metrics["colon_defs"] >= 2 or metrics["colon_per_1k"] > 10.0:
        tips.append(
            {
                "id": "reduce_colons",
                "priority": "medium",
                "title": f"Giảm cấu trúc liệt kê hai chấm ({metrics['colon_defs']} mẫu 'Khái niệm: Giải thích', {metrics['colon_per_1k']}/1k từ)",
                "detail": "Mô hình AI rất hay viết kiểu 'Tên mục: Mô tả'. Chuyển bớt sang câu văn xuôi nối tự nhiên sẽ giảm rõ tín hiệu cấu trúc AI.",
            }
        )

    if metrics["em_dashes"] >= 2:
        tips.append(
            {
                "id": "reduce_em_dashes",
                "priority": "low",
                "title": f"Giảm dấu gạch ngang dài không khoảng trắng ({metrics['em_dashes']} lần '—')",
                "detail": "Thay bớt bằng dấu phẩy, ngoặc đơn hoặc tách thành hai câu ngắn hơn.",
            }
        )

    if metrics["heading_lists"] >= 1:
        tips.append(
            {
                "id": "flatten_heading_lists",
                "priority": "medium",
                "title": f"Gộp bớt bố cục 'Tiêu đề → gạch đầu dòng' ({metrics['heading_lists']} khối)",
                "detail": "Nếu không bắt buộc phải liệt kê, hãy viết thành đoạn văn liên kết tự nhiên thay vì chia mục kiểu dàn ý AI.",
            }
        )

    # 4. Honest statistical / neural warning when few or zero keywords were flagged
    stat_high = False
    if engine_scores:
        stat_high = (
            engine_scores.get("Modern Binoculars", 0.0) >= 0.70
            or engine_scores.get("Fast-DetectGPT", 0.0) >= 0.70
        )
    if effective_score >= SCORE_SUSPICIOUS and (len(phrase_hits) <= 2 or stat_high):
        tips.append(
            {
                "id": "deep_rewrite_needed",
                "priority": "high",
                "title": "Lưu ý quan trọng: Thay vài từ đồng nghĩa sẽ không đủ giảm điểm",
                "detail": (
                    "Các mô hình neural & thống kê (Binoculars, Fast-DetectGPT, DeBERTa/PhoBERT) chấm điểm cao "
                    "vì cách chọn từ và cấu trúc lập luận tổng thể quá 'mượt' và dễ đoán theo mẫu LLM. "
                    "Để giảm % AI thực sự, hãy tự diễn đạt lại theo góc nhìn cá nhân, bỏ các câu rào đón trung tính "
                    "và đưa dẫn chứng/trải nghiệm cụ thể của riêng bạn."
                ),
            }
        )

    # Determine overall coaching status
    if effective_score <= 35.0 and not priority_sentences and not flagged_keywords:
        status = "clean"
    elif effective_score >= SCORE_SUSPICIOUS or len(priority_sentences) >= 2:
        status = "action_needed"
    else:
        status = "polish"

    coaching = {
        "status": status,
        "language": lang,
        "priority_sentences": priority_sentences,
        "tips": tips[:6],
        "metrics": metrics,
    }
    return flagged_keywords, coaching
