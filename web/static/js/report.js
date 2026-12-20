(function () {
    var data = document.getElementById("report-data");
    if (!data) return;

    var reportId = data.dataset.reportId;
    var total = parseInt(data.dataset.enginesTotal, 10);
    var bands = (data.dataset.bands || "30,45,55,80").split(",").map(Number);
    var verdicts = (data.dataset.verdicts || "").split("|");
    var BANDS = ["clean", "low", "suspicious", "likely", "slop"];
    var done = 0;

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

    function highlightMarkers(report) {
        var body = document.getElementById("analyzed-text-body");
        if (!body || !report || !report.engine_results) return;
        var lm = report.engine_results.filter(function (e) { return e.engine_name === "Linguistic Markers"; })[0];
        var markers = lm && lm.details ? (lm.details.match(/"([^"]+)"/g) || []).map(function (m) { return m.slice(1, -1); }) : [];
        if (!markers.length) return;
        var pattern = new RegExp("(" + markers.map(function (m) { return m.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("|") + ")", "gi");
        var text = body.textContent;
        body.textContent = "";
        text.split(pattern).forEach(function (part, i) {
            if (i % 2 === 1) {
                var mark = document.createElement("mark");
                mark.textContent = part;
                body.appendChild(mark);
            } else {
                body.appendChild(document.createTextNode(part));
            }
        });
        var details = document.getElementById("excerpt-details");
        if (details) details.open = true;
    }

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
        highlightMarkers(report);
        var dot = document.getElementById("status-dot");
        if (dot) dot.classList.remove("is-live");
        document.getElementById("status-label").textContent = "Hoàn tất";
        var statusPill = document.getElementById("status-pill");
        if (statusPill) statusPill.classList.add("nb-badge--clean");
        if (report) setScore(report.overall_score, report.engines_flagged, true);
        var fb = document.getElementById("feedback");
        if (fb) fb.hidden = false;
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
    var rawExcerpt = (document.getElementById("analyzed-text-body") || {}).textContent || "";

    if (heatmapBtn && heatmapList) {
        heatmapBtn.addEventListener("click", function () {
            if (!rawExcerpt.trim() || rawExcerpt.trim().length < 50) {
                if (window.nbUI) window.nbUI.toast("Văn bản quá ngắn để phân tích theo đoạn.");
                return;
            }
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
                    heatmapStatus.textContent = (err && err.message) || "Không chạy được Heatmap theo đoạn.";
                    heatmapBtn.textContent = "Chạy Heatmap";
                })
                .finally(function () {
                    heatmapBtn.disabled = false;
                });
        });
    }

    // ---- Feedback ----
    var feedback = document.getElementById("feedback");
    var status = document.getElementById("feedback-status");
    if (feedback) {
        var storageKey = "slopcheck:feedback:" + reportId;
        var savedLabel = null;
        try { savedLabel = localStorage.getItem(storageKey); } catch (e) {}

        var buttons = feedback.querySelectorAll("[data-label]");
        if (savedLabel) {
            buttons.forEach(function (b) {
                b.setAttribute("aria-pressed", b.dataset.label === savedLabel ? "true" : "false");
            });
            var savedButton = feedback.querySelector('[data-label="' + savedLabel + '"]');
            if (status && savedButton) {
                status.textContent = "Đã ghi nhận: " + savedButton.textContent.trim() + ".";
            }
        }

        buttons.forEach(function (btn) {
            btn.addEventListener("click", function () {
                var label = btn.dataset.label;
                fetch("/api/report/" + reportId + "/feedback", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ label: label }),
                })
                    .then(function (r) {
                        if (!r.ok) throw new Error("bad status");
                        buttons.forEach(function (b) {
                            b.setAttribute("aria-pressed", b === btn ? "true" : "false");
                        });
                        try { localStorage.setItem(storageKey, label); } catch (e) {}
                        if (status) status.textContent = "Đã lưu đánh giá cục bộ.";
                    })
                    .catch(function () {
                        if (status) status.textContent = "Không lưu được đánh giá.";
                    });
            });
        });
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
