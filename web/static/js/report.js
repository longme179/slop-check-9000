(function () {
    var data = document.getElementById("report-data");
    if (!data) return;

    var reportId = data.dataset.reportId;
    var total = parseInt(data.dataset.enginesTotal, 10);
    var reportLanguage = data.dataset.language || "auto";
    var reportLanguageOverride = data.dataset.languageOverride || "";
    var bands = (data.dataset.bands || "30,45,55,80").split(",").map(Number);
    var verdicts = (data.dataset.verdicts || "").split("|");
    var BANDS = ["clean", "low", "suspicious", "likely", "slop"];
    var CAT_LABELS = {
        opener: "mở bài rập khuôn",
        closer: "kết bài rập khuôn",
        filler: "cụm đệm AI",
        marker: "từ khóa AI",
        em_dash: "gạch ngang dài AI",
        colon_def: "kiểu liệt kê hai chấm",
    };
    var SEV_BADGE = {
        high: "nb-badge--main",
        medium: "nb-badge--kw-med",
        low: "",
    };
    var PRIORITY_META = {
        high: { label: "Ưu tiên cao", cls: "nb-badge--slop" },
        medium: { label: "Nên sửa", cls: "nb-badge--main" },
        low: { label: "Gợi ý", cls: "nb-badge--blue" },
    };
    var done = 0;
    var lastOverallScore = null;
    var rawExcerpt = (document.getElementById("analyzed-text-body") || {}).textContent || "";

    function bandIndex(score) {
        for (var i = 0; i < bands.length; i++) {
            if (score <= bands[i]) return i;
        }
        return bands.length;
    }

    function setScore(score, flagged, finished) {
        var b = bandIndex(score);
        var bandKey = BANDS[b];
        document.getElementById("score-value").textContent = score.toFixed(1);
        var scoreBox = document.getElementById("score-box");
        if (scoreBox) scoreBox.dataset.band = bandKey;

        document.getElementById("scale").style.setProperty("--score", score);
        document.querySelectorAll(".nb-scale__band").forEach(function (el, i) {
            if (i === b) el.setAttribute("data-active", "");
            else el.removeAttribute("data-active");
        });

        var badge = document.getElementById("verdict");
        badge.className = "nb-badge nb-badge--" + bandKey;
        badge.textContent = verdicts[b] || "";
        badge.hidden = false;

        document.getElementById("summary").textContent = finished
            ? flagged + " / " + total + " engine tự gắn cờ AI. Điểm tổng đã cân bằng theo độ chính xác thực nghiệm của từng engine."
            : "Đã xong " + done + " / " + total + " engine.";
    }

    function setRow(key, score, details) {
        var row = document.getElementById("row-" + key);
        if (!row) return;
        var v = score * 100;
        var bar = document.getElementById("bar-" + key);
        bar.style.setProperty("--v", v.toFixed(1));
        bar.removeAttribute("data-running");
        bar.dataset.band = BANDS[bandIndex(v)];
        var cell = document.getElementById("score-" + key);
        cell.textContent = v.toFixed(1);
        cell.classList.remove("is-pending");

        if (details) {
            row.title = details;
            var detailEl = document.getElementById("detail-" + key);
            if (detailEl) {
                detailEl.textContent = details;
                detailEl.hidden = false;
            }
        }
        if (parseFloat(row.dataset.score) < 0) done++;
        row.dataset.score = v;
        sortRows();

        var prog = done + " / " + total;
        document.getElementById("progress").textContent = prog;
        var pill = document.getElementById("progress-pill");
        if (pill) pill.textContent = prog + " engine";
    }

    function sortRows() {
        var body = document.getElementById("engine-rows");
        Array.prototype.slice.call(body.rows)
            .sort(function (a, b) { return parseFloat(b.dataset.score) - parseFloat(a.dataset.score); })
            .forEach(function (row) { body.appendChild(row); });
    }

    // ---- Sentence-level Inline Highlighting (/api/highlight) ----
    var highlightDoc = document.getElementById("highlight-doc");
    var highlightStatus = document.getElementById("highlight-status");
    var highlightSummaryBadge = document.getElementById("highlight-summary-badge");
    var filterAiBtn = document.getElementById("filter-ai-btn");
    var toggleMarkers = document.getElementById("toggle-markers");
    var kwBar = document.getElementById("flagged-keywords-bar");
    var kwTitle = document.getElementById("flagged-keywords-title");
    var kwChips = document.getElementById("flagged-keywords-chips");
    var jumpEditorBtn = document.getElementById("jump-editor-btn");
    var inspEmpty = document.getElementById("sent-inspector-empty");
    var inspBody = document.getElementById("sent-inspector-body");
    var inspIdx = document.getElementById("insp-idx");
    var inspScore = document.getElementById("insp-score");
    var inspGrad = document.getElementById("insp-grad");
    var inspSecond = document.getElementById("insp-second");
    var inspMarkers = document.getElementById("insp-markers");
    var coachSection = document.getElementById("coach-section");
    var coachStatusBadge = document.getElementById("coach-status-badge");
    var coachCleanBox = document.getElementById("coach-clean-box");
    var coachSentsBlock = document.getElementById("coach-sentences-block");
    var coachSentsEl = document.getElementById("coach-sentences");
    var coachTipsBlock = document.getElementById("coach-tips-block");
    var coachTipsEl = document.getElementById("coach-tips");
    var coachOpenEditorBtn = document.getElementById("coach-open-editor-btn");
    var highlightRan = false;
    var activeSentEl = null;
    var sentLookup = {};
    var kwCyclePos = {};
    var latestKeywords = [];
    var latestHighlightPayload = null;
    var highlightPromise = null;

    function flashElement(el) {
        if (!el) return;
        el.scrollIntoView({ behavior: "smooth", block: "center" });
        el.classList.remove("is-jump-flash");
        void el.offsetWidth;
        el.classList.add("is-jump-flash");
    }

    function jumpToSentence(idx) {
        selectViewTab("sentences");
        var entry = sentLookup[String(idx)];
        if (!entry) return;
        showInspector(entry.sent, entry.el);
        flashElement(entry.el);
    }

    function showInspector(sent, el) {
        if (!inspBody || !inspEmpty) return;
        if (activeSentEl) activeSentEl.classList.remove("is-active");
        activeSentEl = el;
        if (activeSentEl) activeSentEl.classList.add("is-active");

        inspEmpty.hidden = true;
        inspBody.hidden = false;
        inspIdx.textContent = "Câu #" + (sent.index + 1) + " · " + sent.word_count + " từ";

        if (sent.too_short || sent.score === null) {
            inspScore.className = "nb-badge nb-badge--mono";
            inspScore.textContent = "Quá ngắn để chấm riêng (< 5 từ)";
            inspGrad.hidden = true;
            inspSecond.hidden = true;
        } else {
            var b = bandIndex(sent.score);
            inspScore.className = "nb-badge nb-badge--mono nb-badge--" + sent.band;
            inspScore.textContent = sent.score.toFixed(1) + " / 100 · " + (verdicts[b] || sent.band);
            if (sent.signals && typeof sent.signals.gradient === "number") {
                inspGrad.textContent = "Gradient: " + sent.signals.gradient.toFixed(1) + "%";
                inspGrad.hidden = false;
            } else {
                inspGrad.hidden = true;
            }
            if (sent.signals && typeof sent.signals.voi === "number") {
                var extraV = typeof sent.signals.vanguard === "number"
                    ? " · Vanguard: " + sent.signals.vanguard.toFixed(1) + "%"
                    : "";
                inspSecond.textContent = "Voi: " + sent.signals.voi.toFixed(1) + "%" + extraV;
                inspSecond.hidden = false;
            } else if (sent.signals && typeof sent.signals.vanguard === "number") {
                inspSecond.textContent = "Vanguard: " + sent.signals.vanguard.toFixed(1) + "%";
                inspSecond.hidden = false;
            } else if (sent.signals && typeof sent.signals.mmbert === "number") {
                var viParts = ["mmBERT: " + sent.signals.mmbert.toFixed(1) + "%"];
                if (typeof sent.signals.faid === "number") {
                    viParts.push("FAID: " + sent.signals.faid.toFixed(1) + "%");
                }
                if (typeof sent.signals.phobert === "number") {
                    viParts.push("PhoBERT: " + sent.signals.phobert.toFixed(1) + "%");
                }
                inspSecond.textContent = viParts.join(" · ");
                inspSecond.hidden = false;
            } else {
                inspSecond.hidden = true;
            }
        }

        inspMarkers.textContent = "";
        if (sent.markers && sent.markers.length) {
            sent.markers.forEach(function (m) {
                var item = document.createElement("div");
                item.className = "nb-insp-flag";

                var head = document.createElement("div");
                head.className = "nb-insp-flag__head";
                var chip = document.createElement("span");
                var sevCls = SEV_BADGE[m.severity] || "";
                chip.className = "nb-badge" + (sevCls ? " " + sevCls : "");
                chip.textContent = '"' + m.text + '" · ' + (CAT_LABELS[m.category] || m.category);
                head.appendChild(chip);

                if (m.reason) {
                    var reason = document.createElement("span");
                    reason.className = "nb-insp-flag__reason";
                    reason.textContent = m.reason;
                    head.appendChild(reason);
                }
                item.appendChild(head);

                if (m.suggestions && m.suggestions.length) {
                    var sugRow = document.createElement("div");
                    sugRow.className = "nb-insp-flag__sugs";
                    var lbl = document.createElement("span");
                    lbl.textContent = "Gợi ý sửa:";
                    sugRow.appendChild(lbl);
                    m.suggestions.forEach(function (s) {
                        var tag = document.createElement("span");
                        tag.className = "nb-badge nb-badge--clean";
                        tag.textContent = s === "" ? "Lược bỏ cụm này" : '→ "' + s + '"';
                        sugRow.appendChild(tag);
                    });
                    item.appendChild(sugRow);
                }
                inspMarkers.appendChild(item);
            });
            inspMarkers.hidden = false;
        } else {
            inspMarkers.hidden = true;
        }
    }

    function appendSentenceContent(span, sent, sentText, markers) {
        if (!markers || !markers.length) {
            span.appendChild(document.createTextNode(sentText));
            return;
        }
        var cursor = 0;
        markers.forEach(function (m) {
            if (m.start > cursor) {
                span.appendChild(document.createTextNode(sentText.slice(cursor, m.start)));
            }
            var mark = document.createElement("mark");
            mark.className = "nb-phrase-mark";
            mark.dataset.cat = m.category;
            mark.dataset.severity = m.severity || "medium";
            var kwKey = m.category === "em_dash"
                ? "—"
                : sentText.slice(m.start, m.end).trim().toLowerCase().replace(/\s+/g, " ");
            mark.dataset.kwKey = m.category + "::" + kwKey;

            var sugTip = "";
            if (m.suggestions && m.suggestions.length) {
                var labels = m.suggestions.map(function (s) { return s === "" ? "Lược bỏ" : '"' + s + '"'; });
                sugTip = " · Gợi ý: " + labels.join(" / ");
            }
            mark.title = (CAT_LABELS[m.category] || m.category) + (m.reason ? " — " + m.reason : "") + sugTip;
            mark.textContent = sentText.slice(m.start, m.end);
            mark.addEventListener("click", function (e) {
                e.stopPropagation();
                showInspector(sent, span);
            });
            span.appendChild(mark);
            cursor = m.end;
        });
        if (cursor < sentText.length) {
            span.appendChild(document.createTextNode(sentText.slice(cursor)));
        }
    }

    function renderFlaggedKeywordsBar(keywords) {
        if (!kwBar || !kwChips) return;
        kwChips.textContent = "";
        kwCyclePos = {};
        if (!keywords || !keywords.length) {
            kwBar.hidden = true;
            return;
        }
        var totalHits = keywords.reduce(function (acc, k) { return acc + (k.count || 0); }, 0);
        if (kwTitle) {
            kwTitle.textContent = "Từ khóa & dấu hiệu AI bị gắn cờ (" + totalHits + " vị trí — bấm để nhảy tới):";
        }
        keywords.forEach(function (kw) {
            var btn = document.createElement("button");
            btn.type = "button";
            btn.className = "nb-kw-chip nb-kw-chip--" + (kw.severity || "medium");
            btn.textContent = kw.label + (kw.count > 1 ? " ×" + kw.count : "");
            btn.title = (kw.reason || "") + (kw.suggestions && kw.suggestions.length
                ? " · Gợi ý: " + kw.suggestions.map(function (s) { return s === "" ? "Lược bỏ" : s; }).join(" / ")
                : "");
            var fullKey = kw.category + "::" + kw.key;
            btn.addEventListener("click", function () {
                if (toggleMarkers && !toggleMarkers.checked) {
                    toggleMarkers.checked = true;
                    highlightDoc.classList.remove("hide-markers");
                }
                var marks = Array.prototype.slice.call(highlightDoc.querySelectorAll(".nb-phrase-mark"))
                    .filter(function (el) { return el.dataset.kwKey === fullKey; });
                if (!marks.length) return;
                var pos = kwCyclePos[fullKey] || 0;
                var target = marks[pos % marks.length];
                kwCyclePos[fullKey] = (pos + 1) % marks.length;
                var sentEl = target.closest(".nb-sent");
                if (sentEl && sentLookup[sentEl.dataset.idx]) {
                    showInspector(sentLookup[sentEl.dataset.idx].sent, sentEl);
                }
                flashElement(target);
            });
            kwChips.appendChild(btn);
        });
        kwBar.hidden = false;
    }

    function renderCoaching(coaching) {
        if (!coachSection || !coaching) return;
        coachSection.hidden = false;

        if (coachStatusBadge) {
            if (coaching.status === "clean") {
                coachStatusBadge.className = "nb-badge nb-badge--mono nb-badge--clean";
                coachStatusBadge.textContent = "VĂN PHONG TỰ NHIÊN";
            } else if (coaching.status === "action_needed") {
                coachStatusBadge.className = "nb-badge nb-badge--mono nb-badge--slop";
                coachStatusBadge.textContent = "CẦN CHỈNH SỬA ƯU TIÊN";
            } else {
                coachStatusBadge.className = "nb-badge nb-badge--mono nb-badge--main";
                coachStatusBadge.textContent = "CÓ THỂ CHỈNH NHẸ";
            }
        }

        if (coachCleanBox) {
            coachCleanBox.hidden = coaching.status !== "clean";
        }

        // Priority sentences
        var pSents = coaching.priority_sentences || [];
        if (coachSentsBlock && coachSentsEl) {
            coachSentsEl.textContent = "";
            if (pSents.length) {
                pSents.forEach(function (ps) {
                    var card = document.createElement("div");
                    card.className = "nb-coach-sent";

                    var top = document.createElement("div");
                    top.className = "nb-coach-sent__head";
                    var left = document.createElement("div");
                    left.className = "nb-coach-sent__badges";
                    var idxBadge = document.createElement("span");
                    idxBadge.className = "nb-badge nb-badge--mono";
                    idxBadge.textContent = "Câu #" + (ps.index + 1);
                    var scBadge = document.createElement("span");
                    scBadge.className = "nb-badge nb-badge--mono nb-badge--" + ps.band;
                    scBadge.textContent = ps.score.toFixed(1) + " / 100";
                    left.appendChild(idxBadge);
                    left.appendChild(scBadge);

                    var goBtn = document.createElement("button");
                    goBtn.type = "button";
                    goBtn.className = "nb-btn nb-btn--neutral nb-btn--sm";
                    goBtn.textContent = "Đi tới câu";
                    goBtn.addEventListener("click", function () { jumpToSentence(ps.index); });

                    top.appendChild(left);
                    top.appendChild(goBtn);

                    var quote = document.createElement("p");
                    quote.className = "nb-coach-sent__text";
                    quote.textContent = '"' + ps.preview + '"';

                    var why = document.createElement("p");
                    why.className = "nb-meta";
                    why.style.margin = "4px 0 0";
                    why.textContent = "Lý do: " + ps.reason;

                    card.appendChild(top);
                    card.appendChild(quote);
                    card.appendChild(why);
                    coachSentsEl.appendChild(card);
                });
                coachSentsBlock.hidden = false;
            } else {
                coachSentsBlock.hidden = true;
            }
        }

        // Actionable checklist tips
        var tips = coaching.tips || [];
        if (coachTipsBlock && coachTipsEl) {
            coachTipsEl.textContent = "";
            if (tips.length) {
                tips.forEach(function (tip) {
                    var item = document.createElement("article");
                    item.className = "nb-coach-tip";
                    var meta = PRIORITY_META[tip.priority] || PRIORITY_META.low;
                    var head = document.createElement("div");
                    head.className = "nb-coach-tip__head";
                    var badge = document.createElement("span");
                    badge.className = "nb-badge nb-badge--mono " + meta.cls;
                    badge.textContent = meta.label;
                    var title = document.createElement("strong");
                    title.textContent = tip.title;
                    head.appendChild(badge);
                    head.appendChild(title);

                    var desc = document.createElement("p");
                    desc.className = "nb-coach-tip__detail";
                    desc.textContent = tip.detail;

                    item.appendChild(head);
                    item.appendChild(desc);
                    coachTipsEl.appendChild(item);
                });
                coachTipsBlock.hidden = false;
            } else {
                coachTipsBlock.hidden = true;
            }
        }
    }

    function renderHighlightedDoc(text, payload) {
        if (!highlightDoc) return;
        var sents = payload.sentences || [];
        var frag = document.createDocumentFragment();
        var cursor = 0;
        var topSent = null;
        var topEl = null;
        sentLookup = {};

        sents.forEach(function (s) {
            if (s.start > cursor) {
                frag.appendChild(document.createTextNode(text.slice(cursor, s.start)));
            }
            var span = document.createElement("span");
            var bandClass = s.too_short ? "nb-sent--short" : "nb-sent--" + s.band;
            span.className = "nb-sent " + bandClass;
            span.dataset.band = s.too_short ? "short" : s.band;
            span.dataset.idx = String(s.index);
            span.tabIndex = 0;
            appendSentenceContent(span, s, text.slice(s.start, s.end), s.markers);

            span.addEventListener("mouseenter", function () { showInspector(s, span); });
            span.addEventListener("click", function () { showInspector(s, span); });
            span.addEventListener("focus", function () { showInspector(s, span); });

            sentLookup[String(s.index)] = { sent: s, el: span };
            if (!s.too_short && typeof s.score === "number") {
                if (!topSent || s.score > topSent.score) {
                    topSent = s;
                    topEl = span;
                }
            }
            frag.appendChild(span);
            cursor = s.end;
        });

        if (cursor < text.length) {
            frag.appendChild(document.createTextNode(text.slice(cursor)));
        }

        highlightDoc.textContent = "";
        highlightDoc.appendChild(frag);

        latestKeywords = payload.flagged_keywords || [];
        renderFlaggedKeywordsBar(latestKeywords);
        renderCoaching(payload.coaching);
        renderEditorKeywords();

        var sum = payload.summary || {};
        var flaggedSents = (sum.ai_sentences || 0) + (sum.suspicious_sentences || 0);
        var flaggedPhrases = sum.flagged_phrases || 0;
        if (highlightSummaryBadge) {
            highlightSummaryBadge.textContent =
                flaggedSents + " / " + (sum.scored || 0) + " câu nghi AI" +
                (flaggedPhrases > 0 ? " · " + flaggedPhrases + " từ khóa AI" : "");
            highlightSummaryBadge.className = "nb-badge nb-badge--mono " + (
                (sum.ai_sentences || 0) > 0 ? "nb-badge--slop" :
                (sum.suspicious_sentences || 0) > 0 ? "nb-badge--suspicious" : "nb-badge--clean"
            );
        }
        if (highlightStatus) {
            highlightStatus.textContent =
                "Đã chấm " + (sum.scored || 0) + " câu trong " + Math.round(payload.elapsed_ms || 0) +
                " ms. Bấm vào câu hoặc từ khóa tô nổi để xem gợi ý sửa.";
        }
        if (topSent && topEl) {
            showInspector(topSent, topEl);
        }
    }

    function runSentenceHighlight() {
        if (highlightRan || !highlightDoc) return;
        highlightRan = true;
        var trimmed = rawExcerpt.trim();
        if (trimmed.length < 50) {
            if (highlightSummaryBadge) highlightSummaryBadge.textContent = "Quá ngắn";
            if (highlightStatus) highlightStatus.textContent = "Văn bản dưới 50 ký tự — không đủ dài để phân tích từng câu.";
            return;
        }
        if (highlightSummaryBadge) highlightSummaryBadge.textContent = "Đang chấm câu…";
        if (highlightStatus) highlightStatus.textContent = "Đang phân tích từng câu, gắn cờ từ khóa AI và lập hướng dẫn chỉnh sửa…";

        highlightPromise = fetch("/api/highlight", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: trimmed, report_id: reportId }),
        })
            .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
            .then(function (res) {
                if (!res.ok) throw new Error(res.d && (res.d.error || res.d.detail));
                latestHighlightPayload = res.d;
                renderHighlightedDoc(trimmed, res.d);
            })
            .catch(function (err) {
                if (highlightSummaryBadge) highlightSummaryBadge.textContent = "Lỗi chấm câu";
                if (highlightStatus) {
                    highlightStatus.textContent = (err && err.message) || "Không thể chấm điểm từng câu cho văn bản này.";
                }
            })
            .finally(function () {
                if (window.nbUI && window.nbUI.refreshHud) window.nbUI.refreshHud();
            });
    }

    if (filterAiBtn && highlightDoc) {
        filterAiBtn.addEventListener("click", function () {
            var next = filterAiBtn.getAttribute("aria-pressed") !== "true";
            filterAiBtn.setAttribute("aria-pressed", next ? "true" : "false");
            highlightDoc.classList.toggle("is-ai-only", next);
        });
    }

    if (toggleMarkers && highlightDoc) {
        toggleMarkers.addEventListener("change", function () {
            highlightDoc.classList.toggle("hide-markers", !toggleMarkers.checked);
        });
    }

    // ---- View Mode Tabs (Theo câu / Theo đoạn / Sửa & Quét lại) ----
    var viewTabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"][data-view]'));
    var heatmapLoaded = false;

    function selectViewTab(view) {
        viewTabs.forEach(function (t) {
            var on = t.dataset.view === view;
            t.setAttribute("aria-selected", on ? "true" : "false");
            t.tabIndex = on ? 0 : -1;
            var panel = document.getElementById(t.getAttribute("aria-controls"));
            if (panel) panel.hidden = !on;
        });
        if (view === "paragraphs" && !heatmapLoaded) {
            runParagraphHeatmap();
        }
        if (view === "editor") {
            renderEditorKeywords();
            updateEditorMeta();
        }
    }

    viewTabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
            selectViewTab(tab.dataset.view);
        });
    });

    if (jumpEditorBtn) {
        jumpEditorBtn.addEventListener("click", function () { selectViewTab("editor"); });
    }
    if (coachOpenEditorBtn) {
        coachOpenEditorBtn.addEventListener("click", function () {
            selectViewTab("editor");
            var sec = document.getElementById("highlight-section");
            if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    }

    // ---- Inline Editor & Honest Re-scan ----
    var editorTextarea = document.getElementById("editor-textarea");
    var editorKwPanel = document.getElementById("editor-kw-panel");
    var editorKwCount = document.getElementById("editor-kw-count");
    var editorKwList = document.getElementById("editor-kw-list");
    var editorWordMeta = document.getElementById("editor-word-meta");
    var editorUndoBtn = document.getElementById("editor-undo-btn");
    var editorResetBtn = document.getElementById("editor-reset-btn");
    var editorCopyBtn = document.getElementById("editor-copy-btn");
    var editorRescanBtn = document.getElementById("editor-rescan-btn");
    var undoStack = [];

    function escapeRegex(s) {
        return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    function buildKwRegex(kw) {
        if (kw.category === "em_dash") return /—/g;
        return new RegExp("(^|[^\\p{L}\\p{N}_])(" + escapeRegex(kw.key) + ")(?=[^\\p{L}\\p{N}_]|$)", "giu");
    }

    function countKwInText(text, kw) {
        if (!text) return 0;
        var m = text.match(buildKwRegex(kw));
        return m ? m.length : 0;
    }

    function matchCase(original, replacement) {
        if (!replacement) return "";
        if (original && original[0] === original[0].toUpperCase() && original[0] !== original[0].toLowerCase()) {
            return replacement[0].toUpperCase() + replacement.slice(1);
        }
        return replacement;
    }

    function applyQuickReplace(kw, replacement) {
        if (!editorTextarea) return;
        var before = editorTextarea.value;
        var after = before;
        var re = buildKwRegex(kw);

        if (kw.category === "em_dash") {
            after = before.replace(/(\w)—(\w)/gu, "$1" + replacement + "$2");
        } else {
            after = before.replace(re, function (_, lead, matched) {
                return lead + matchCase(matched, replacement);
            });
            if (replacement === "") {
                // Tidy orphaned punctuation/spaces after removing a cliché phrase.
                after = after
                    .replace(/([.!?]\s*|^|\n)\s*[,;:]\s*/g, "$1")
                    .replace(/[ \t]{2,}/g, " ")
                    .replace(/ +([,.;:!?])/g, "$1")
                    .replace(/(^|[.!?]\s+|\n)([a-zà-ỹđ])/gu, function (_, pre, ch) {
                        return pre + ch.toUpperCase();
                    });
            }
        }

        if (after === before) return;
        undoStack.push(before);
        if (undoStack.length > 15) undoStack.shift();
        editorTextarea.value = after;
        if (editorUndoBtn) editorUndoBtn.disabled = false;
        renderEditorKeywords();
        updateEditorMeta();
        if (window.nbUI) {
            window.nbUI.toast(
                replacement === ""
                    ? 'Đã lược bỏ "' + kw.label + '"'
                    : 'Đã thay "' + kw.label + '" → "' + replacement + '"'
            );
        }
    }

    function updateEditorMeta() {
        if (!editorTextarea || !editorWordMeta) return;
        var txt = editorTextarea.value.trim();
        var words = txt ? txt.split(/\s+/).length : 0;
        var remaining = 0;
        latestKeywords.forEach(function (kw) {
            if (kw.can_replace) remaining += countKwInText(txt, kw);
        });
        editorWordMeta.textContent = words.toLocaleString("vi-VN") + " từ" +
            (latestKeywords.length ? " · Còn " + remaining + " vị trí từ khóa AI có thể thay nhanh" : "");
    }

    function renderEditorKeywords() {
        if (!editorKwPanel || !editorKwList || !editorTextarea) return;
        editorKwList.textContent = "";
        var text = editorTextarea.value;
        var active = latestKeywords.filter(function (kw) {
            return countKwInText(text, kw) > 0;
        });
        if (!latestKeywords.length) {
            editorKwPanel.hidden = true;
            return;
        }
        editorKwPanel.hidden = false;
        if (editorKwCount) {
            editorKwCount.textContent = active.length
                ? "Còn " + active.length + " nhóm từ khóa AI trong bản nháp"
                : "Đã xử lý sạch các từ khóa AI gắn cờ!";
        }
        if (!active.length) return;

        active.forEach(function (kw) {
            var count = countKwInText(text, kw);
            var row = document.createElement("div");
            row.className = "nb-editor-kw__row";

            var info = document.createElement("div");
            info.className = "nb-editor-kw__info";
            var badge = document.createElement("span");
            var sevCls = SEV_BADGE[kw.severity] || "";
            badge.className = "nb-badge" + (sevCls ? " " + sevCls : "");
            badge.textContent = kw.label + (count > 1 ? " ×" + count : "");
            info.appendChild(badge);
            if (kw.reason) {
                var r = document.createElement("span");
                r.className = "nb-meta";
                r.textContent = kw.reason;
                info.appendChild(r);
            }
            row.appendChild(info);

            if (kw.can_replace && kw.suggestions && kw.suggestions.length) {
                var actions = document.createElement("div");
                actions.className = "nb-editor-kw__actions";
                kw.suggestions.forEach(function (sug) {
                    var btn = document.createElement("button");
                    btn.type = "button";
                    btn.className = "nb-btn nb-btn--neutral nb-btn--sm";
                    btn.textContent = sug === "" ? "Lược bỏ" : '→ "' + sug + '"';
                    btn.addEventListener("click", function () { applyQuickReplace(kw, sug); });
                    actions.appendChild(btn);
                });
                row.appendChild(actions);
            }
            editorKwList.appendChild(row);
        });
    }

    if (editorTextarea) {
        editorTextarea.addEventListener("input", function () {
            renderEditorKeywords();
            updateEditorMeta();
        });
    }
    if (editorUndoBtn && editorTextarea) {
        editorUndoBtn.addEventListener("click", function () {
            if (!undoStack.length) return;
            editorTextarea.value = undoStack.pop();
            editorUndoBtn.disabled = undoStack.length === 0;
            renderEditorKeywords();
            updateEditorMeta();
        });
    }
    if (editorResetBtn && editorTextarea) {
        editorResetBtn.addEventListener("click", function () {
            if (editorTextarea.value === rawExcerpt) return;
            undoStack.push(editorTextarea.value);
            editorTextarea.value = rawExcerpt;
            if (editorUndoBtn) editorUndoBtn.disabled = false;
            renderEditorKeywords();
            updateEditorMeta();
            if (window.nbUI) window.nbUI.toast("Đã khôi phục văn bản gốc.");
        });
    }
    if (editorCopyBtn && editorTextarea) {
        editorCopyBtn.addEventListener("click", function () {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(editorTextarea.value).then(
                    function () { if (window.nbUI) window.nbUI.toast("Đã sao chép bản chỉnh sửa!"); },
                    function () { if (window.nbUI) window.nbUI.toast("Không thể truy cập clipboard."); }
                );
            }
        });
    }
    // ---- 1-click Re-score with Opposite Language Mode (EN <-> VI) ----
    var switchLangBtn = document.getElementById("switch-lang-btn");
    if (switchLangBtn) {
        switchLangBtn.addEventListener("click", function () {
            var targetLang = switchLangBtn.dataset.targetLang;
            var txt = rawExcerpt.trim();
            if (!targetLang || txt.length < 50) return;
            switchLangBtn.disabled = true;
            switchLangBtn.textContent = "Đang chấm lại (" + targetLang.toUpperCase() + ")…";
            fetch("/api/web/analyze", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text: txt, fast: false, language: targetLang }),
            })
                .then(function (r) { return r.json().then(function (d) { return { status: r.status, d: d }; }); })
                .then(function (res) {
                    if (res.status === 200 && res.d && res.d.report_id) {
                        window.location.href = "/report/" + res.d.report_id;
                        return;
                    }
                    throw new Error((res.d && (res.d.error || res.d.detail)) || "Không thể chấm lại lúc này.");
                })
                .catch(function (err) {
                    if (window.nbUI) window.nbUI.toast((err && err.message) || "Không thể kết nối server.");
                    switchLangBtn.disabled = false;
                    switchLangBtn.textContent = "Chấm lại chế độ " + targetLang.toUpperCase();
                });
        });
    }

    if (editorRescanBtn && editorTextarea) {
        editorRescanBtn.addEventListener("click", function () {
            var edited = editorTextarea.value.trim();
            if (edited.length < 50) {
                if (window.nbUI) window.nbUI.toast("Văn bản cần ít nhất 50 ký tự để quét lại.");
                return;
            }
            editorRescanBtn.disabled = true;
            editorRescanBtn.textContent = "Đang gửi quét lại…";
            // Send ONLY plain edited text to the exact same scoring endpoint — zero lenient bias.
            var rescanBody = { text: edited, fast: false };
            if (reportLanguageOverride === "en" || reportLanguageOverride === "vi") {
                rescanBody.language = reportLanguageOverride;
            }
            fetch("/api/web/analyze", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(rescanBody),
            })
                .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, status: r.status, d: d }; }); })
                .then(function (res) {
                    if (res.status === 200 && res.d && res.d.report_id) {
                        if (typeof lastOverallScore === "number") {
                            try {
                                sessionStorage.setItem(
                                    "sc9k_rescan_" + res.d.report_id,
                                    JSON.stringify({ fromId: reportId, fromScore: lastOverallScore })
                                );
                            } catch (_) {}
                        }
                        window.location.href = "/report/" + res.d.report_id;
                        return;
                    }
                    throw new Error((res.d && (res.d.error || res.d.detail)) || "Không thể quét lại lúc này.");
                })
                .catch(function (err) {
                    if (window.nbUI) window.nbUI.toast((err && err.message) || "Không thể kết nối server.");
                    editorRescanBtn.disabled = false;
                    editorRescanBtn.textContent = "Quét lại để kiểm tra % AI mới";
                });
        });
    }

    // ---- Wait timer & SSE stream ----
    var waitBox = document.getElementById("report-wait");
    var elapsedEl = document.getElementById("elapsed");
    var waitNote = document.getElementById("wait-note");
    var startedAt = Date.now();
    var waitTimer = setInterval(function () {
        var secs = Math.floor((Date.now() - startedAt) / 1000);
        if (waitBox) waitBox.hidden = false;
        if (elapsedEl) elapsedEl.textContent = Math.floor(secs / 60) + ":" + ("0" + (secs % 60)).slice(-2);
        if (secs >= 25 && waitNote && !waitNote.textContent) {
            waitNote.textContent = "(đang nạp model hoặc xử lý bài dài…)";
        }
    }, 1000);

    function stopWait() {
        clearInterval(waitTimer);
        if (waitBox) waitBox.hidden = true;
    }

    function renderScoreDelta(newScore) {
        var deltaEl = document.getElementById("score-delta");
        if (!deltaEl || typeof newScore !== "number") return;
        try {
            var raw = sessionStorage.getItem("sc9k_rescan_" + reportId);
            if (!raw) return;
            var prev = JSON.parse(raw);
            if (typeof prev.fromScore !== "number") return;
            var diff = newScore - prev.fromScore;
            var sign = diff > 0 ? "+" : "";
            deltaEl.textContent =
                "So với bản cũ: " + prev.fromScore.toFixed(1) + " → " + newScore.toFixed(1) +
                " (" + (Math.abs(diff) < 0.05 ? "không đổi" : sign + diff.toFixed(1)) + ")";
            deltaEl.className = "nb-badge nb-badge--mono " + (
                diff <= -0.1 ? "nb-badge--clean" : diff >= 0.1 ? "nb-badge--likely" : ""
            );
            deltaEl.hidden = false;
        } catch (_) {}
    }

    function finish(report) {
        stopWait();
        var dot = document.getElementById("status-dot");
        if (dot) dot.classList.remove("is-live");
        document.getElementById("status-label").textContent = "Hoàn tất";
        var statusPill = document.getElementById("status-pill");
        if (statusPill) statusPill.classList.add("nb-badge--clean");
        if (report) {
            lastOverallScore = report.overall_score;
            setScore(report.overall_score, report.engines_flagged, true);
            renderScoreDelta(report.overall_score);
        }
        if (window.nbUI && window.nbUI.refreshHud) window.nbUI.refreshHud();
        runSentenceHighlight();
    }

    function loadReport() {
        return fetch("/api/report/" + reportId)
            .then(function (r) { return r.ok ? r.json() : null; })
            .catch(function () { return null; });
    }

    var date = document.getElementById("report-date");
    if (date && date.dataset.created) {
        var iso = date.dataset.created;
        var d = new Date(/Z|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + "Z");
        date.textContent = d.toLocaleString("vi-VN");
    }

    var stream = new EventSource("/api/stream/" + reportId);
    stream.onmessage = function (event) {
        var msg = JSON.parse(event.data);
        if (msg.done) {
            stream.close();
            loadReport().then(finish);
            return;
        }
        setRow(msg.key, msg.score, msg.details);
        if (msg.score_final !== false) {
            setScore(msg.overall_score, msg.engines_flagged, false);
        } else {
            document.getElementById("summary").textContent = "Đã xong " + done + " / " + total + " engine.";
            if (msg.score_range) {
                document.getElementById("score-value").textContent =
                    Math.round(msg.score_range[0]) + "–" + Math.round(msg.score_range[1]);
            }
        }
    };

    stream.addEventListener("running", function (event) {
        var key = JSON.parse(event.data).key;
        var bar = document.getElementById("bar-" + key);
        var cell = document.getElementById("score-" + key);
        if (!bar || bar.dataset.band) return;
        bar.dataset.running = "";
        if (cell) cell.textContent = "Đang chạy";
        var row = document.getElementById("row-" + key);
        if (row && row.dataset.score === "-1") {
            row.dataset.score = "-0.5";
            sortRows();
        }
    });

    stream.onerror = function () {
        stream.close();
        loadReport().then(finish);
    };

    // ---- Export Standalone Highlighted HTML ----
    var exportHtmlBtn = document.getElementById("export-html-btn");
    if (exportHtmlBtn) {
        exportHtmlBtn.addEventListener("click", function () {
            exportHtmlBtn.disabled = true;
            exportHtmlBtn.textContent = "Đang xuất…";
            var ready = highlightPromise ? highlightPromise.catch(function () {}) : Promise.resolve();
            ready
                .then(function () {
                    return fetch("/api/report/" + reportId + "/export", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ highlight: latestHighlightPayload }),
                    });
                })
                .then(function (resp) {
                    if (!resp.ok) throw new Error("Xuất HTML thất bại (HTTP " + resp.status + ")");
                    return resp.blob();
                })
                .then(function (blob) {
                    var url = URL.createObjectURL(blob);
                    var a = document.createElement("a");
                    a.href = url;
                    a.download = "slopcheck-" + reportId + "-highlighted.html";
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
                    if (window.nbUI) window.nbUI.toast("Đã xuất tệp HTML có highlight!");
                })
                .catch(function (err) {
                    if (window.nbUI) window.nbUI.toast((err && err.message) || "Không thể xuất tệp HTML.");
                })
                .finally(function () {
                    exportHtmlBtn.disabled = false;
                    exportHtmlBtn.textContent = "Xuất HTML";
                });
        });
    }

    // ---- Copy link ----
    var copy = document.getElementById("copy-btn");
    function showCopied() {
        if (window.nbUI) window.nbUI.toast("Đã sao chép đường dẫn báo cáo!");
        copy.textContent = "Đã chép";
        setTimeout(function () { copy.textContent = "Sao chép link"; }, 2000);
    }
    copy.addEventListener("click", function () {
        var url = window.location.href;
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(url).then(showCopied, function () {
                if (window.nbUI) window.nbUI.toast("Không thể truy cập clipboard.");
            });
        }
    });

    // ---- Paragraph Heatmap (/api/paragraph-score) ----
    var heatmapBtn = document.getElementById("heatmap-btn");
    var heatmapList = document.getElementById("heatmap-list");
    var heatmapStatus = document.getElementById("heatmap-status");

    function runParagraphHeatmap() {
        if (!heatmapBtn || !heatmapList) return;
        if (!rawExcerpt.trim() || rawExcerpt.trim().length < 50) {
            if (window.nbUI) window.nbUI.toast("Văn bản quá ngắn để phân tích theo đoạn.");
            return;
        }
        heatmapLoaded = true;
        heatmapBtn.disabled = true;
        heatmapBtn.textContent = "Đang phân tích…";
        heatmapStatus.textContent = "Đang chấm điểm từng đoạn văn…";

        var paraBody = { text: rawExcerpt };
        if (reportLanguageOverride === "en" || reportLanguageOverride === "vi") {
            paraBody.language = reportLanguageOverride;
        } else if (reportLanguage === "en" || reportLanguage === "vi") {
            paraBody.language = reportLanguage;
        }
        fetch("/api/paragraph-score", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(paraBody),
        })
            .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
            .then(function (res) {
                if (!res.ok) throw new Error(res.d && (res.d.error || res.d.detail));
                var paras = res.d.paragraphs || [];
                heatmapList.textContent = "";
                if (!paras.length) {
                    heatmapStatus.textContent = "Không tách được đoạn văn nào đủ dài để chấm điểm.";
                    return;
                }
                paras.forEach(function (p, idx) {
                    var sc = typeof p.score === "number" ? (p.score <= 1 ? p.score * 100 : p.score) : 0;
                    var bIdx = bandIndex(sc);
                    var bandKey = BANDS[bIdx];
                    var card = document.createElement("article");
                    card.className = "nb-para nb-para--" + bandKey;

                    var head = document.createElement("div");
                    head.className = "nb-para__head";

                    var label = document.createElement("span");
                    label.className = "nb-badge nb-badge--mono";
                    label.textContent = "Đoạn " + (idx + 1) + (p.word_count ? " · " + p.word_count + " từ" : "");

                    var scoreTag = document.createElement("span");
                    scoreTag.className = "nb-badge nb-badge--mono nb-badge--" + bandKey;
                    scoreTag.textContent = sc.toFixed(1) + " / 100";

                    head.appendChild(label);
                    head.appendChild(scoreTag);

                    var bodyP = document.createElement("p");
                    bodyP.className = "nb-para__text";
                    bodyP.textContent = p.text || "";

                    card.appendChild(head);
                    card.appendChild(bodyP);
                    heatmapList.appendChild(card);
                });
                heatmapList.hidden = false;
                heatmapStatus.textContent = "Đã chấm xong " + paras.length + " đoạn văn (xanh: sạch, vàng: đáng nghi, cam/đỏ: tín hiệu AI cao).";
                heatmapBtn.textContent = "Chạy lại Heatmap";
            })
            .catch(function (err) {
                heatmapLoaded = false;
                heatmapStatus.textContent = (err && err.message) || "Không chạy được Heatmap theo đoạn.";
                heatmapBtn.textContent = "Chạy lại Heatmap";
            })
            .finally(function () {
                heatmapBtn.disabled = false;
                if (window.nbUI && window.nbUI.refreshHud) window.nbUI.refreshHud();
            });
    }

    if (heatmapBtn) {
        heatmapBtn.addEventListener("click", runParagraphHeatmap);
    }

    // ---- Website builder markers (URL reports only) ----
    var site = document.getElementById("site-check");
    if (site) {
        fetch("/api/scan/site", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url: site.dataset.url, include_text: false }),
        })
            .then(function (r) { return r.ok ? r.json() : null; })
            .then(function (d) {
                if (!d || !d.site) return;
                var s = d.site;
                var names = s.builders.map(function (b) { return b.name; });
                document.getElementById("site-verdict").textContent = s.verdict;
                var list = document.getElementById("site-evidence");
                list.textContent = "";
                s.builders.forEach(function (b) {
                    b.evidence.forEach(function (ev) {
                        var li = document.createElement("li");
                        li.textContent = (names.length > 1 ? b.name + ": " : "") + ev;
                        list.appendChild(li);
                    });
                });
                if (s.generator) {
                    var li = document.createElement("li");
                    li.textContent = "Thẻ Generator: " + s.generator;
                    list.appendChild(li);
                }
                site.hidden = false;
            })
            .catch(function () {});
    }
})();
