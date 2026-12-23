"""Standalone self-contained HTML report exporter with exact engine highlight colors.

Generates a single offline .html file (zero external assets, 100% XSS-escaped)
preserving sentence band colors, AI keyword flags, replacement suggestions,
personalized writing coach tips, 12-engine breakdown, and print-to-PDF styling.
"""

from __future__ import annotations

import html
import json

from app.config import SCORE_CLEAN, SCORE_LIKELY_AI, SCORE_LOW_RISK, SCORE_SUSPICIOUS
from app.highlighter import score_to_band
from app.schemas import AnalysisReport

_BAND_LABELS = {
    "clean": "Sạch — nhiều khả năng do người viết",
    "low": "Nguy cơ thấp",
    "suspicious": "Đáng nghi",
    "likely": "Nhiều khả năng do AI viết",
    "slop": "Phát hiện Slop (AI rõ rệt)",
}

_CAT_LABELS = {
    "opener": "mở bài rập khuôn",
    "closer": "kết bài rập khuôn",
    "filler": "cụm đệm AI",
    "marker": "từ khóa AI",
    "em_dash": "gạch ngang dài AI",
    "colon_def": "kiểu liệt kê hai chấm",
}

_PRIORITY_LABELS = {
    "high": ("Ưu tiên cao", "b-slop"),
    "medium": ("Nên sửa", "b-main"),
    "low": ("Gợi ý", "b-blue"),
}


def _esc(val: object) -> str:
    return html.escape(str(val or ""), quote=True)


def _safe_json_for_script(obj: object) -> str:
    """Serialize JSON safely for embedding inside a <script> tag."""
    return (
        json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _render_sentence_inner(sent_text: str, markers: list[dict]) -> str:
    if not markers:
        return _esc(sent_text)
    parts: list[str] = []
    cursor = 0
    for m in markers:
        s = max(0, min(int(m.get("start", 0)), len(sent_text)))
        e = max(s, min(int(m.get("end", 0)), len(sent_text)))
        if s > cursor:
            parts.append(_esc(sent_text[cursor:s]))
        cat = str(m.get("category", "marker"))
        sev = str(m.get("severity", "medium"))
        reason = str(m.get("reason", ""))
        sugs = m.get("suggestions") or []
        sug_str = ""
        if sugs:
            sug_labels = ["Lược bỏ" if x == "" else f'"{x}"' for x in sugs]
            sug_str = " · Gợi ý: " + " / ".join(sug_labels)
        tip = _CAT_LABELS.get(cat, cat) + (f" — {reason}" if reason else "") + sug_str
        parts.append(
            f'<mark class="pm" data-sev="{_esc(sev)}" title="{_esc(tip)}">'
            f"{_esc(sent_text[s:e])}</mark>"
        )
        cursor = e
    if cursor < len(sent_text):
        parts.append(_esc(sent_text[cursor:]))
    return "".join(parts)


def _render_highlighted_body(text: str, sentences: list[dict]) -> str:
    if not sentences:
        return _esc(text)
    parts: list[str] = []
    cursor = 0
    for s in sentences:
        start = max(0, min(int(s.get("start", 0)), len(text)))
        end = max(start, min(int(s.get("end", 0)), len(text)))
        if start > cursor:
            parts.append(_esc(text[cursor:start]))
        too_short = bool(s.get("too_short"))
        band = "short" if too_short else str(s.get("band", "clean"))
        score = s.get("score")
        idx = int(s.get("index", 0))
        if too_short or score is None:
            tip = f"Câu #{idx + 1}: Quá ngắn (< 5 từ)"
        else:
            tip = f"Câu #{idx + 1}: {float(score):.1f}/100 ({_BAND_LABELS.get(band, band)})"
        inner = _render_sentence_inner(text[start:end], s.get("markers") or [])
        parts.append(
            f'<span class="sent s-{_esc(band)}" data-idx="{idx}" tabindex="0" '
            f'title="{_esc(tip)}">{inner}</span>'
        )
        cursor = end
    if cursor < len(text):
        parts.append(_esc(text[cursor:]))
    return "".join(parts)


def _render_coaching_html(coaching: dict | None) -> str:
    if not coaching:
        return ""
    status = str(coaching.get("status", "clean"))
    if status == "clean":
        badge = '<span class="badge b-clean">VĂN PHONG TỰ NHIÊN</span>'
        body = (
            '<div class="clean-box">Văn bản này có giọng văn tự nhiên và gần như không '
            "mang dấu hiệu rập khuôn của AI — không cần chỉnh sửa ép buộc.</div>"
        )
    else:
        badge = (
            '<span class="badge b-slop">CẦN CHỈNH SỬA ƯU TIÊN</span>'
            if status == "action_needed"
            else '<span class="badge b-main">CÓ THỂ CHỈNH NHẸ</span>'
        )
        blocks: list[str] = []
        p_sents = coaching.get("priority_sentences") or []
        if p_sents:
            items = []
            for ps in p_sents:
                p_band = str(ps.get("band", "likely"))
                items.append(
                    '<div class="item-card">'
                    '<div class="item-head">'
                    f'<span class="badge mono">Câu #{int(ps.get("index", 0)) + 1}</span>'
                    f'<span class="badge mono b-{_esc(p_band)}">{float(ps.get("score", 0)):.1f} / 100</span>'
                    "</div>"
                    f'<p class="quote">"{_esc(ps.get("preview", ""))}"</p>'
                    f'<p class="muted">Lý do: {_esc(ps.get("reason", ""))}</p>'
                    "</div>"
                )
            blocks.append(
                '<h3>Câu cần ưu tiên viết lại</h3><div class="stack">'
                + "".join(items)
                + "</div>"
            )
        tips = coaching.get("tips") or []
        if tips:
            t_items = []
            for tip in tips:
                lbl, cls = _PRIORITY_LABELS.get(
                    str(tip.get("priority", "low")), ("Gợi ý", "b-blue")
                )
                t_items.append(
                    '<div class="item-card">'
                    '<div class="item-head">'
                    f'<span class="badge mono {cls}">{_esc(lbl)}</span>'
                    f'<strong>{_esc(tip.get("title", ""))}</strong>'
                    "</div>"
                    f'<p class="tip-desc">{_esc(tip.get("detail", ""))}</p>'
                    "</div>"
                )
            blocks.append(
                '<h3>Việc nên làm để giảm điểm AI</h3><div class="stack">'
                + "".join(t_items)
                + "</div>"
            )
        body = "".join(blocks)

    return (
        '<section class="card sec">'
        '<div class="sec-head">'
        f'<div><div class="row"><h2>Hướng dẫn giảm tỉ lệ % AI</h2>{badge}</div>'
        '<p class="sub">Đề xuất riêng theo các tín hiệu thực tế phát hiện trong bài viết này.</p></div>'
        "</div>"
        f"{body}</section>"
    )


def _render_engines_table(report: AnalysisReport) -> str:
    ordered = sorted(report.engine_results or [], key=lambda r: -r.score)
    rows: list[str] = []
    for r in ordered:
        pct = round(r.score * 100.0, 1)
        band = score_to_band(pct)
        detail = (
            f'<div class="eng-detail">{_esc(r.details)}</div>' if r.details else ""
        )
        rows.append(
            "<tr>"
            f'<td><strong>{_esc(r.engine_name)}</strong>'
            f'<div class="eng-desc">{_esc(r.description)}</div>{detail}</td>'
            f'<td class="bar-cell"><div class="bar"><i class="b-{band}" style="width:{pct:.1f}%"></i></div></td>'
            f'<td class="score-cell">{pct:.1f}</td>'
            "</tr>"
        )
    return (
        '<section class="card sec">'
        '<div class="sec-head">'
        "<h2>Điểm chi tiết từng engine</h2>"
        f'<span class="badge mono b-main">{len(ordered)} / {report.engines_total} engine</span>'
        "</div>"
        '<div class="tbl-wrap"><table><thead><tr>'
        '<th>Bộ kiểm tra</th><th>Khả năng AI</th><th style="text-align:right">Điểm</th>'
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"
        "</section>"
    )


_EXPORT_CSS = """
:root{--bg:#FEF9C3;--card:#FFFFFF;--main:#FACC00;--fg:#000000;--muted:rgba(0,0,0,.68);
--clean:#05E17A;--low:#8AE500;--suspicious:#FACC00;--likely:#FF7A05;--slop:#FF4D50;}
*{box-sizing:border-box}
body{margin:0;padding:24px 16px 48px;font-family:'Be Vietnam Pro','Inter',system-ui,-apple-system,sans-serif;
font-size:15px;line-height:1.6;color:var(--fg);background:var(--bg);}
.wrap{max-width:980px;margin:0 auto;}
.card{background:var(--card);border:2px solid #000;border-radius:6px;box-shadow:4px 4px 0 #000;padding:20px;}
.sec{margin-top:20px;}
.head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;}
.row{display:flex;flex-wrap:wrap;align-items:center;gap:8px;}
h1{margin:0;font-size:22px;font-weight:800;}
h2{margin:0;font-size:18px;font-weight:800;}
h3{margin:16px 0 8px;font-size:13.5px;font-weight:800;text-transform:uppercase;letter-spacing:.02em;}
.sub,.muted{margin:4px 0 0;font-size:13px;color:var(--muted);}
.badge{display:inline-flex;align-items:center;padding:3px 9px;border:2px solid #000;border-radius:5px;
font-size:12px;font-weight:700;background:#fff;line-height:1.35;}
.mono{font-family:'JetBrainsMono Nerd Font','JetBrains Mono',ui-monospace,monospace;}
.b-main{background:var(--main);}.b-clean{background:var(--clean);}.b-low{background:var(--low);}
.b-suspicious{background:var(--suspicious);}.b-likely{background:var(--likely);}.b-slop{background:var(--slop);}
.b-blue{background:#93C5FD;}.b-med{background:#FEF08A;}
.btn{display:inline-flex;align-items:center;height:32px;padding:0 12px;border:2px solid #000;border-radius:5px;
background:#fff;color:#000;font:700 13px/1 inherit;cursor:pointer;box-shadow:2px 2px 0 #000;}
.btn:hover{transform:translate(2px,2px);box-shadow:none;}
.btn-main{background:var(--main);}
.btn[aria-pressed="true"]{background:var(--main);transform:translate(2px,2px);box-shadow:none;}
.readout{display:grid;grid-template-columns:168px minmax(0,1fr);gap:20px;align-items:center;margin-top:16px;}
.score-box{padding:18px 12px;border:2px solid #000;border-radius:6px;box-shadow:4px 4px 0 #000;text-align:center;}
.score-num{display:block;font-size:44px;font-weight:800;line-height:1;}
.score-max{display:inline-block;margin-top:8px;padding:2px 8px;border:2px solid #000;border-radius:4px;background:#fff;font-size:12px;font-weight:700;}
.scale{position:relative;display:flex;height:20px;border:2px solid #000;border-radius:5px;margin:10px 0 6px;}
.scale span{height:100%;border-right:2px solid #000;opacity:.38;}
.scale span:last-of-type{border-right:0;}
.scale span.on{opacity:1;}
.marker{position:absolute;top:-5px;bottom:-5px;width:8px;transform:translateX(-50%);background:#fff;border:2.5px solid #000;border-radius:2px;box-shadow:2px 2px 0 #000;}
.toolbar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px 14px;
padding:10px 12px;margin:14px 0 12px;background:var(--bg);border:2px solid #000;border-radius:5px;}
.legend{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;font-size:12.5px;font-weight:700;}
.sw{display:inline-flex;align-items:center;gap:6px;}
.sw i{display:inline-block;width:14px;height:14px;border:2px solid #000;border-radius:3px;}
.sw-kw i{width:20px;background:#FACC00;box-shadow:inset 0 -3px 0 #DC2626;}
.doc{padding:20px 22px;border:2px solid #000;border-radius:6px;background:#fff;white-space:pre-wrap;
word-break:break-word;font-size:15px;line-height:2.15;}
.sent{border-radius:3px;padding:2px 4px;-webkit-box-decoration-break:clone;box-decoration-break:clone;cursor:pointer;}
.s-suspicious{background:#FEF08A;}.s-likely{background:#FDBA74;}.s-slop{background:#FCA5A5;}
.sent:hover,.sent.is-active{box-shadow:inset 0 -2.5px 0 #000;outline:none;}
.doc.ai-only .s-clean,.doc.ai-only .s-low,.doc.ai-only .s-short{opacity:.32;}
.pm{background:#FEF08A;color:#000;font-weight:700;border:1.5px solid #000;border-radius:3px;
padding:1px 5px 2px;margin:0 1px;-webkit-box-decoration-break:clone;box-decoration-break:clone;}
.pm[data-sev="high"]{background:#FACC00;box-shadow:inset 0 -2.5px 0 #DC2626;}
.pm[data-sev="low"]{background:rgba(255,255,255,.92);border-style:dashed;}
.doc.hide-pm .pm{background:transparent;color:inherit;font-weight:inherit;border:0;box-shadow:none;padding:0;margin:0;}
.insp{margin-top:12px;padding:12px 14px;border:2px solid #000;border-radius:5px;background:var(--bg);font-size:13px;}
.insp-flag{margin-top:8px;padding:8px 10px;border:1.5px solid #000;border-radius:4px;background:#fff;}
.stack{display:flex;flex-direction:column;gap:10px;}
.item-card{padding:12px 14px;border:2px solid #000;border-radius:5px;background:#fff;box-shadow:2px 2px 0 #000;}
.item-head{display:flex;flex-wrap:wrap;align-items:center;gap:8px;}
.quote,.tip-desc{margin:6px 0 0;font-size:14px;line-height:1.55;}
.clean-box{margin-top:12px;padding:12px 14px;border:2px solid #000;border-radius:5px;background:#DCFCE7;font-weight:700;}
.sec-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px;}
.tbl-wrap{overflow-x:auto;border:2px solid #000;border-radius:5px;}
table{width:100%;border-collapse:collapse;font-size:13.5px;}
thead tr{background:var(--main);border-bottom:2px solid #000;}
th,td{padding:10px 12px;border-bottom:1.5px solid #000;text-align:left;vertical-align:middle;}
tbody tr:last-child td{border-bottom:0;}
.eng-desc{font-size:12px;color:var(--muted);margin-top:2px;}
.eng-detail{font-size:11.5px;font-family:ui-monospace,monospace;color:rgba(0,0,0,.78);margin-top:3px;}
.bar-cell{width:26%;min-width:120px;}
.bar{height:14px;border:2px solid #000;border-radius:4px;background:#fff;overflow:hidden;}
.bar i{display:block;height:100%;}
.score-cell{text-align:right;font-weight:800;font-family:ui-monospace,monospace;white-space:nowrap;}
.foot{margin-top:18px;text-align:center;font-size:12px;color:var(--muted);}
@media (max-width:680px){.readout{grid-template-columns:1fr;}}
@media print{
  *{-webkit-print-color-adjust:exact !important;print-color-adjust:exact !important;}
  body{background:#fff;padding:0;}
  .card,.score-box,.item-card{box-shadow:none;}
  .no-print{display:none !important;}
  .sec{break-inside:avoid;}
}
"""

_EXPORT_JS = """
(function(){
  var dataEl=document.getElementById('sc-data');
  var doc=document.getElementById('sc-doc');
  var insp=document.getElementById('sc-insp');
  if(!dataEl||!doc)return;
  var sents=[];
  try{sents=JSON.parse(dataEl.textContent||'[]');}catch(_){}
  var byIdx={};sents.forEach(function(s){byIdx[String(s.index)]=s;});
  var activeEl=null;
  var CAT={opener:'mở bài rập khuôn',closer:'kết bài rập khuôn',filler:'cụm đệm AI',marker:'từ khóa AI',em_dash:'gạch ngang dài AI',colon_def:'kiểu liệt kê hai chấm'};
  function show(idx,el){
    if(!insp)return;
    var s=byIdx[String(idx)];if(!s)return;
    if(activeEl)activeEl.classList.remove('is-active');
    activeEl=el;if(el)el.classList.add('is-active');
    insp.textContent='';
    var row=document.createElement('div');row.className='row';
    var b1=document.createElement('span');b1.className='badge mono';b1.textContent='Câu #'+(s.index+1)+' · '+s.word_count+' từ';row.appendChild(b1);
    var b2=document.createElement('span');
    if(s.too_short||s.score===null){b2.className='badge mono';b2.textContent='Quá ngắn (< 5 từ)';}
    else{b2.className='badge mono b-'+s.band;b2.textContent=Number(s.score).toFixed(1)+' / 100';}
    row.appendChild(b2);
    if(s.signals){Object.keys(s.signals).forEach(function(k){
      var sb=document.createElement('span');sb.className='badge mono';sb.textContent=k+': '+s.signals[k]+'%';row.appendChild(sb);
    });}
    insp.appendChild(row);
    if(s.markers&&s.markers.length){
      s.markers.forEach(function(m){
        var f=document.createElement('div');f.className='insp-flag';
        var r1=document.createElement('div');r1.className='row';
        var mb=document.createElement('span');mb.className='badge '+(m.severity==='high'?'b-main':m.severity==='medium'?'b-med':'');
        mb.textContent='"'+m.text+'" · '+(CAT[m.category]||m.category);r1.appendChild(mb);
        if(m.reason){var rs=document.createElement('span');rs.className='muted';rs.textContent=m.reason;r1.appendChild(rs);}
        f.appendChild(r1);
        if(m.suggestions&&m.suggestions.length){
          var r2=document.createElement('div');r2.className='row';r2.style.marginTop='6px';
          var lb=document.createElement('strong');lb.textContent='Gợi ý sửa:';r2.appendChild(lb);
          m.suggestions.forEach(function(sg){
            var t=document.createElement('span');t.className='badge b-clean';t.textContent=sg===''?'Lược bỏ cụm này':'→ "'+sg+'"';r2.appendChild(t);
          });
          f.appendChild(r2);
        }
        insp.appendChild(f);
      });
    }
  }
  doc.querySelectorAll('.sent').forEach(function(el){
    el.addEventListener('click',function(){show(el.dataset.idx,el);});
    el.addEventListener('mouseenter',function(){show(el.dataset.idx,el);});
  });
  var tm=document.getElementById('sc-toggle-pm');
  if(tm)tm.addEventListener('change',function(){doc.classList.toggle('hide-pm',!tm.checked);});
  var fa=document.getElementById('sc-filter-ai');
  if(fa)fa.addEventListener('click',function(){
    var on=fa.getAttribute('aria-pressed')!=='true';
    fa.setAttribute('aria-pressed',on?'true':'false');
    doc.classList.toggle('ai-only',on);
  });
  var pr=document.getElementById('sc-print');
  if(pr)pr.addEventListener('click',function(){window.print();});
})();
"""


def render_html_export(report: AnalysisReport, highlight: dict) -> str:
    """Render a standalone, offline-ready HTML report with exact engine highlight colors."""
    overall_band = score_to_band(report.overall_score)
    verdict_vi = _BAND_LABELS.get(overall_band, report.overall_verdict)
    lang_label = report.language.upper() if report.language != "other" else "AUTO"
    lang_mode = "thủ công" if report.language_override else "tự động"
    created_str = report.created_at.strftime("%Y-%m-%d %H:%M UTC")
    text = report.text_excerpt.strip()

    sentences = highlight.get("sentences") or []
    summary = highlight.get("summary") or {}
    flagged_sents = int(summary.get("ai_sentences", 0)) + int(
        summary.get("suspicious_sentences", 0)
    )
    scored_sents = int(summary.get("scored", 0))
    flagged_phrases = int(summary.get("flagged_phrases", 0))
    summary_pill = f"{flagged_sents} / {scored_sents} câu nghi AI" + (
        f" · {flagged_phrases} từ khóa AI" if flagged_phrases else ""
    )

    doc_html = _render_highlighted_body(text, sentences)
    coach_html = _render_coaching_html(highlight.get("coaching"))
    engines_html = _render_engines_table(report)
    sents_json = _safe_json_for_script(sentences)

    marker_left = f"clamp(6px, {min(max(report.overall_score, 0.0), 100.0):.1f}%, calc(100% - 6px))"
    source_fact = (
        f"Nguồn: {_esc(report.source)}"
        if report.source_type == "url"
        else "Văn bản dán trực tiếp"
    )

    band_defs = [
        ("clean", SCORE_CLEAN, "30%"),
        ("low", SCORE_LOW_RISK, "15%"),
        ("suspicious", SCORE_SUSPICIOUS, "10%"),
        ("likely", SCORE_LIKELY_AI, "25%"),
        ("slop", 100.0, "20%"),
    ]
    scale_spans = "".join(
        f'<span class="b-{k}{" on" if k == overall_band else ""}" style="width:{w}"></span>'
        for k, _, w in band_defs
    )

    return (
        "<!DOCTYPE html>\n"
        '<html lang="vi">\n<head>\n'
        '<meta charset="UTF-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"<title>Báo cáo #{_esc(report.id)} — Slop-Check 9000</title>\n"
        f"<style>{_EXPORT_CSS}</style>\n"
        "</head>\n<body>\n"
        '<main class="wrap">\n'
        '<section class="card">\n'
        '<div class="head">\n'
        "<div>\n"
        '<div class="row">'
        f'<span class="badge mono b-main">SLOP-CHECK 9000</span>'
        f"<h1>Báo cáo #{_esc(report.id)}</h1>"
        "</div>\n"
        f'<p class="sub">Xuất từ phân tích cục bộ · {_esc(created_str)}</p>\n'
        "</div>\n"
        '<div class="row no-print">'
        '<button type="button" class="btn btn-main" id="sc-print">In / Lưu PDF</button>'
        "</div>\n"
        "</div>\n"
        '<div class="readout">\n'
        f'<div class="score-box b-{overall_band}">'
        f'<span class="score-num mono">{report.overall_score:.1f}</span>'
        '<span class="score-max mono">/ 100</span>'
        "</div>\n"
        "<div>\n"
        '<div class="row">'
        f'<span class="badge b-{overall_band}">{_esc(verdict_vi)}</span>'
        f'<span class="badge mono b-blue">{report.engines_flagged} / {report.engines_total} engine gắn cờ</span>'
        "</div>\n"
        f'<div class="scale" aria-hidden="true">{scale_spans}'
        f'<div class="marker" style="left:{marker_left}"></div></div>\n'
        '<div class="row" style="margin-top:10px">'
        f'<span class="badge mono">{report.word_count:,} từ</span>'
        f'<span class="badge">{source_fact}</span>'
        f'<span class="badge mono">Chế độ: {_esc(lang_label)} ({lang_mode})</span>'
        "</div>\n"
        "</div>\n"
        "</div>\n"
        "</section>\n"
        '<section class="card sec">\n'
        '<div class="sec-head">\n'
        "<div><h2>Văn bản đã tô màu theo phân tích AI</h2>"
        '<p class="sub">Màu nền phản ánh xác suất AI từng câu; các cụm tô nổi là từ khóa/dấu hiệu AI.</p></div>\n'
        f'<span class="badge mono b-main">{_esc(summary_pill)}</span>\n'
        "</div>\n"
        '<div class="toolbar">\n'
        '<div class="legend">'
        '<span class="sw"><i style="background:#FEF08A"></i>45–55 Đáng nghi</span>'
        '<span class="sw"><i style="background:#FDBA74"></i>55–80 Khả năng AI</span>'
        '<span class="sw"><i style="background:#FCA5A5"></i>80–100 AI rõ rệt</span>'
        '<span class="sw sw-kw"><i></i>Từ khóa AI</span>'
        "</div>\n"
        '<div class="row no-print">'
        '<label class="row" style="font-size:13px;font-weight:700;cursor:pointer">'
        '<input type="checkbox" id="sc-toggle-pm" checked> Tô nổi từ khóa AI</label>'
        '<button type="button" class="btn" id="sc-filter-ai" aria-pressed="false">Chỉ nổi bật câu AI</button>'
        "</div>\n"
        "</div>\n"
        f'<div class="doc" id="sc-doc">{doc_html}</div>\n'
        '<div class="insp no-print" id="sc-insp">Di chuột hoặc bấm vào bất kỳ câu nào phía trên để xem điểm AI và gợi ý sửa từ khóa.</div>\n'
        "</section>\n"
        f"{coach_html}\n"
        f"{engines_html}\n"
        '<p class="foot">Tạo bởi Slop-Check 9000 · Báo cáo HTML độc lập (không yêu cầu kết nối mạng)</p>\n'
        "</main>\n"
        f'<script type="application/json" id="sc-data">{sents_json}</script>\n'
        f"<script>{_EXPORT_JS}</script>\n"
        "</body>\n</html>\n"
    )
