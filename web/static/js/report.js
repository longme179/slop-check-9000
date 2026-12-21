(function () {
    var data = document.getElementById("report-data");
    if (!data) return;

    var reportId = data.dataset.reportId;
    var total = parseInt(data.dataset.enginesTotal, 10);
    var bands = (data.dataset.bands || "30,45,55,80").split(",").map(Number);
    var verdicts = (data.dataset.verdicts || "").split("|");
    var BANDS = ["clean", "low", "suspicious", "likely", "slop"];
    var CAT_LABELS = {
        opener: "mở bài rập khuôn",
        closer: "kết bài rập khuôn",
        filler: "cụm đệm AI",
        marker: "từ khóa AI",
    };
    var done = 0;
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
    var inspEmpty = document.getElementById("sent-inspector-empty");
    var inspBody = document.getElementById("sent-inspector-body");
    var inspIdx = document.getElementById("insp-idx");
    var inspScore = document.getElementById("insp-score");
    var inspGrad = document.getElementById("insp-grad");
    var inspSecond = document.getElementById("insp-second");
    var inspMarkers = document.getElementById("insp-markers");
    var highlightRan = false;
    var activeSentEl = null;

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
            var lbl = document.createElement("span");
            lbl.textContent = "Cụm từ AI:";
            inspMarkers.appendChild(lbl);
            sent.markers.forEach(function (m) {
                var chip = document.createElement("span");
                chip.className = "nb-badge nb-badge--main";
                chip.textContent = '"' + m.text + '" (' + (CAT_LABELS[m.category] || m.category) + ")";
                inspMarkers.appendChild(chip);
            });
            inspMarkers.hidden = false;
        } else {
            inspMarkers.hidden = true;
        }
    }

    function appendSentenceContent(span, sentText, markers) {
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
            mark.title = CAT_LABELS[m.category] || m.category;
            mark.textContent = sentText.slice(m.start, m.end);
            span.appendChild(mark);
            cursor = m.end;
        });
        if (cursor < sentText.length) {
            span.appendChild(document.createTextNode(sentText.slice(cursor)));
        }
    }

    function renderHighlightedDoc(text, payload) {
        if (!highlightDoc) return;
        var sents = payload.sentences || [];
        var frag = document.createDocumentFragment();
        var cursor = 0;
        var topSent = null;
        var topEl = null;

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
            appendSentenceContent(span, text.slice(s.start, s.end), s.markers);

            span.addEventListener("mouseenter", function () { showInspector(s, span); });
            span.addEventListener("click", function () { showInspector(s, span); });
            span.addEventListener("focus", function () { showInspector(s, span); });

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

        var sum = payload.summary || {};
        var flaggedSents = (sum.ai_sentences || 0) + (sum.suspicious_sentences || 0);
        if (highlightSummaryBadge) {
            highlightSummaryBadge.textContent = flaggedSents + " / " + (sum.scored || 0) + " câu nghi AI";
            highlightSummaryBadge.className = "nb-badge nb-badge--mono " + (
                (sum.ai_sentences || 0) > 0 ? "nb-badge--slop" :
                (sum.suspicious_sentences || 0) > 0 ? "nb-badge--suspicious" : "nb-badge--clean"
            );
        }
        if (highlightStatus) {
            highlightStatus.textContent =
                "Đã chấm " + (sum.scored || 0) + " câu trong " + Math.round(payload.elapsed_ms || 0) +
                " ms. Di chuột hoặc bấm vào bất kỳ câu nào để xem chi tiết.";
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
        if (highlightStatus) highlightStatus.textContent = "Đang phân tích từng câu và tìm cụm từ AI…";

        fetch("/api/highlight", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: trimmed }),
        })
            .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
            .then(function (res) {
                if (!res.ok) throw new Error(res.d && (res.d.error || res.d.detail));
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

    // ---- View Mode Tabs (Theo câu / Theo đoạn) ----
    var viewTabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"][data-view]'));
    var heatmapLoaded = false;

    viewTabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
            var view = tab.dataset.view;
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
        });
    });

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

    function finish(report) {
        stopWait();
        var dot = document.getElementById("status-dot");
        if (dot) dot.classList.remove("is-live");
        document.getElementById("status-label").textContent = "Hoàn tất";
        var statusPill = document.getElementById("status-pill");
        if (statusPill) statusPill.classList.add("nb-badge--clean");
        if (report) setScore(report.overall_score, report.engines_flagged, true);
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

        fetch("/api/paragraph-score", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: rawExcerpt }),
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
