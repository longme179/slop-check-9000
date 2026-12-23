(function () {
    var form = document.getElementById("analyze-form");
    if (!form) return;

    var SAMPLE = "In today’s fast-paced digital landscape, effective communication has never been more important. Whether you are collaborating with a remote team or engaging with customers across the globe, the ability to convey ideas clearly can make all the difference. Moreover, clear communication fosters trust, enhances productivity, and ultimately drives success. By embracing best practices such as active listening, concise messaging, and regular feedback, organizations can unlock their full potential. In conclusion, investing in communication skills is not just a nice-to-have; it is a strategic imperative that empowers individuals and teams to thrive in an ever-evolving world.";
    var SHORT_WORDS = 80;
    var SUBMIT = {
        text: "Phân tích văn bản",
        document: "Chọn tệp để đọc",
        url: "Phân tích trang web",
        site: "Kiểm tra website",
    };

    var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"][data-tab]'));
    var textInput = document.getElementById("text-input");
    var urlInput = document.getElementById("url-input");
    var siteInput = document.getElementById("site-input");
    var fastCheckbox = document.getElementById("fast-mode");
    var fastWrap = document.getElementById("fast-toggle-wrap");
    var langWrap = document.getElementById("lang-toggle-wrap");
    var langInput = document.getElementById("lang-input");
    var langBtns = Array.prototype.slice.call(document.querySelectorAll(".nb-lang-btn[data-lang]"));
    var selectedLang = "auto";
    var toolbar = document.getElementById("form-toolbar");
    var meta = document.getElementById("tool-meta");
    var submit = document.getElementById("submit-btn");
    var sampleBtn = document.getElementById("sample-btn");
    var current = "text";
    var queueAbort = null;

    function setLanguageMode(lang, persist) {
        selectedLang = (lang === "en" || lang === "vi") ? lang : "auto";
        if (langInput) langInput.value = selectedLang;
        langBtns.forEach(function (btn) {
            btn.setAttribute("aria-pressed", btn.dataset.lang === selectedLang ? "true" : "false");
        });
        if (persist) {
            try { localStorage.setItem("sc9k_lang_mode", selectedLang); } catch (_) {}
        }
    }

    if (langBtns.length) {
        try {
            var savedLang = localStorage.getItem("sc9k_lang_mode");
            if (savedLang === "en" || savedLang === "vi" || savedLang === "auto") {
                setLanguageMode(savedLang, false);
            }
        } catch (_) {}
        langBtns.forEach(function (btn) {
            btn.addEventListener("click", function () {
                setLanguageMode(btn.dataset.lang, true);
            });
        });
    }

    function selectTab(name, focus) {
        current = name;
        tabs.forEach(function (tab) {
            var on = tab.dataset.tab === name;
            tab.setAttribute("aria-selected", on ? "true" : "false");
            tab.tabIndex = on ? 0 : -1;
            var panel = document.getElementById(tab.getAttribute("aria-controls"));
            if (panel) panel.hidden = !on;
            if (on && focus) tab.focus();
        });
        urlInput.disabled = name !== "url";
        textInput.disabled = name !== "text";
        if (toolbar) toolbar.hidden = name === "history";
        if (SUBMIT[name]) submit.textContent = SUBMIT[name];
        sampleBtn.hidden = name !== "text";
        if (fastWrap) fastWrap.hidden = name !== "text" && name !== "url";
        if (langWrap) langWrap.hidden = name !== "text" && name !== "url";
        hideNotice();
        updateMeta();
        if (name === "history") loadHistory();
    }

    tabs.forEach(function (tab, i) {
        tab.addEventListener("click", function () {
            selectTab(tab.dataset.tab, false);
        });
        tab.addEventListener("keydown", function (e) {
            if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
                var dir = e.key === "ArrowRight" ? 1 : -1;
                var next = tabs[(i + dir + tabs.length) % tabs.length];
                selectTab(next.dataset.tab, true);
            }
        });
    });

    function countWords(text) {
        var dense = (text.match(/[぀-ヿ㐀-鿿가-힯฀-๿]/g) || []).length;
        var spaced = text.replace(/[぀-ヿ㐀-鿿가-힯฀-๿]/g, " ").trim();
        return dense + (spaced ? spaced.split(/\s+/).length : 0);
    }

    function updateMeta() {
        if (current !== "text") {
            meta.textContent = "";
            return;
        }
        var n = countWords(textInput.value);
        meta.textContent = n === 0
            ? "Dán tối thiểu 80 từ để điểm tin cậy hơn (nhấn Ctrl+Enter để quét nhanh)."
            : n.toLocaleString("vi-VN") + " từ" + (n < SHORT_WORDS ? " — dưới 80 từ điểm chỉ là tín hiệu yếu." : " · Đủ độ dài khuyến nghị.");
    }

    textInput.addEventListener("input", updateMeta);

    sampleBtn.addEventListener("click", function () {
        textInput.value = SAMPLE;
        updateMeta();
        textInput.focus();
    });

    form.addEventListener("keydown", function (e) {
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            form.requestSubmit();
        }
    });

    var notice = document.getElementById("tool-notice");
    function showNotice(message) {
        document.getElementById("tool-notice-text").textContent = message;
        notice.hidden = false;
    }
    function hideNotice() {
        notice.hidden = true;
    }

    function busy(on) {
        submit.disabled = on;
        submit.setAttribute("aria-busy", on ? "true" : "false");
    }

    // ---- Document upload ----
    var fileInput = document.getElementById("file-input");
    var drop = document.getElementById("drop-zone");
    var uploadStatus = document.getElementById("upload-status");
    var TYPES_HINT = uploadStatus.textContent;

    function readFile(file) {
        if (!file) return;
        uploadStatus.textContent = "Đang đọc " + file.name + "…";
        var body = new FormData();
        body.append("file", file);
        fetch("/api/extract", { method: "POST", body: body })
            .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
            .then(function (res) {
                if (!res.ok || !res.d.text) throw new Error(res.d && res.d.error);
                uploadStatus.textContent = TYPES_HINT;
                textInput.value = res.d.text;
                selectTab("text", false);
                meta.textContent = "Đã trích xuất " + file.name + " (" + countWords(res.d.text).toLocaleString("vi-VN") + " từ). Kiểm tra rồi bấm Phân tích.";
                textInput.focus();
            })
            .catch(function (err) {
                uploadStatus.textContent = TYPES_HINT;
                showNotice((err && err.message) || "Không đọc được tệp này. Hãy dùng .pdf, .docx, .txt hoặc .md dưới 10 MB.");
            })
            .finally(function () { fileInput.value = ""; });
    }

    fileInput.addEventListener("change", function () { readFile(fileInput.files && fileInput.files[0]); });
    ["dragenter", "dragover"].forEach(function (type) {
        drop.addEventListener(type, function (e) { e.preventDefault(); drop.classList.add("is-dragging"); });
    });
    ["dragleave", "drop"].forEach(function (type) {
        drop.addEventListener(type, function () { drop.classList.remove("is-dragging"); });
    });
    drop.addEventListener("drop", function (e) {
        e.preventDefault();
        readFile(e.dataTransfer.files && e.dataTransfer.files[0]);
    });

    // ---- Submit ----
    form.addEventListener("submit", function (e) {
        e.preventDefault();
        hideNotice();
        if (current === "document") { fileInput.click(); return; }
        if (current === "site") { runSiteCheck(siteInput.value.trim()); return; }

        var body = {
            fast: Boolean(fastCheckbox && fastCheckbox.checked),
            language: selectedLang,
        };
        if (current === "url") {
            var url = urlInput.value.trim();
            if (!/^https?:\/\/\S+\.\S+/.test(url)) {
                showNotice("Hãy nhập địa chỉ trang web bắt đầu bằng http:// hoặc https://");
                urlInput.focus();
                return;
            }
            body.url = url;
        } else {
            if (!textInput.value.trim()) {
                showNotice("Hãy dán văn bản cần phân tích.");
                textInput.focus();
                return;
            }
            body.text = textInput.value.trim();
        }

        busy(true);
        queueAbort = new AbortController();
        fetch("/api/web/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
            signal: queueAbort.signal,
        })
            .then(function (resp) {
                return resp.json().then(function (data) {
                    if (resp.status === 200) { window.location.href = "/report/" + data.report_id; return; }
                    if (resp.status === 202) { showQueue(data); pollQueue(data.ticket_id); return; }
                    showNotice(data.error || "Có lỗi xảy ra. Vui lòng thử lại.");
                    busy(false);
                });
            })
            .catch(function (err) {
                if (err.name === "AbortError") return;
                showNotice("Không thể kết nối tới server cục bộ. Server đã bật chưa?");
                busy(false);
            });
    });

    // ---- Queue Dialog ----
    var overlay = document.getElementById("queue-overlay");
    function showQueue(data) {
        updateQueue(data);
        if (window.nbUI) window.nbUI.openModal(overlay, submit);
        else overlay.hidden = false;
    }
    function hideQueue() {
        if (window.nbUI) window.nbUI.closeModal(overlay);
        else overlay.hidden = true;
    }
    function updateQueue(data) {
        var pos = data.position || 1;
        var title = document.getElementById("queue-title");
        var desc = document.getElementById("queue-desc");
        var wait = document.getElementById("queue-wait");
        if (data.status === "processing") {
            title.textContent = "Đang xử lý…";
            desc.textContent = "Bài của bạn đang được các engine chấm điểm.";
            wait.textContent = "";
            return;
        }
        title.textContent = pos === 1 ? "Bạn ở vị trí kế tiếp" : "Vị trí #" + pos + " trong hàng đợi";
        desc.textContent = "Các engine đang bận. Báo cáo sẽ tự mở ngay khi đến lượt.";
        wait.textContent = "Ước tính chờ: ~" + Math.ceil((data.estimated_wait_ms || 5000) / 1000) + " giây";
    }
    function pollQueue(ticketId) {
        var attempts = 0;
        function poll() {
            if (++attempts > 240) {
                hideQueue();
                busy(false);
                showNotice("Hàng đợi quá thời gian chờ. Vui lòng thử lại.");
                return;
            }
            fetch("/api/queue/ticket/" + ticketId, { signal: queueAbort.signal })
                .then(function (resp) {
                    if (resp.status === 404) {
                        hideQueue();
                        busy(false);
                        showNotice("Vé hàng đợi đã hết hạn. Vui lòng thử lại.");
                        return;
                    }
                    return resp.json().then(function (data) {
                        if (resp.status === 200 && data.report_id) {
                            window.location.href = "/report/" + data.report_id;
                            return;
                        }
                        updateQueue(data);
                        setTimeout(poll, 500);
                    });
                })
                .catch(function (err) { if (err.name !== "AbortError") setTimeout(poll, 1000); });
        }
        setTimeout(poll, 500);
    }

    document.getElementById("queue-cancel").addEventListener("click", function () {
        if (queueAbort) queueAbort.abort();
        hideQueue();
        busy(false);
        submit.focus();
    });

    // ---- Website builder check ----
    function runSiteCheck(url) {
        if (!url) { showNotice("Hãy nhập tên miền hoặc đường dẫn website."); siteInput.focus(); return; }
        busy(true);
        fetch("/api/scan/site", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url: url }),
        })
            .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
            .then(function (res) {
                if (!res.ok) { showNotice(res.d.error || res.d.detail || "Không thể kiểm tra trang này."); return; }
                renderSite(res.d);
            })
            .catch(function () { showNotice("Không thể kết nối tới server cục bộ."); })
            .finally(function () { busy(false); });
    }

    function renderSite(d) {
        var box = document.getElementById("site-result");
        var s = d.site;
        var several = s.builders.length > 1;
        document.getElementById("site-result-host").textContent = new URL(d.final_url).hostname;
        document.getElementById("site-result-verdict").textContent = s.verdict;
        var list = document.getElementById("site-result-evidence");
        list.textContent = "";
        s.builders.forEach(function (b) {
            b.evidence.forEach(function (ev) {
                var li = document.createElement("li");
                li.textContent = (several ? b.name + ": " : "") + ev;
                list.appendChild(li);
            });
        });
        if (s.generator) {
            var li = document.createElement("li");
            li.textContent = "Thẻ Generator: " + s.generator;
            list.appendChild(li);
        }
        var text = document.getElementById("site-result-text");
        var full = document.getElementById("site-result-full");
        if (d.text) {
            var reads = { clean: "có dấu hiệu người viết", mixed: "tín hiệu pha trộn", ai: "có dấu hiệu AI tạo" };
            text.textContent = "Nội dung trang (" + d.text.word_count + " từ) " + (reads[d.text.verdict] || "đã được quét nhanh") + ".";
            full.hidden = false;
            full.onclick = function () {
                selectTab("url", false);
                urlInput.value = d.final_url;
                form.requestSubmit();
            };
        } else {
            text.textContent = "Trang này có quá ít văn bản tĩnh để chấm điểm nội dung.";
            full.hidden = true;
        }
        box.hidden = false;
        box.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    // ---- Local Scan History ----
    var historyList = document.getElementById("history-list");
    var historyRefresh = document.getElementById("history-refresh");

    function scoreBandClass(score) {
        if (score <= 30) return "nb-badge--clean";
        if (score <= 45) return "nb-badge--low";
        if (score <= 55) return "nb-badge--suspicious";
        if (score <= 80) return "nb-badge--likely";
        return "nb-badge--slop";
    }

    function loadHistory() {
        if (!historyList) return;
        historyList.innerHTML = '<div class="nb-empty">Đang tải lịch sử…</div>';
        fetch("/api/local/history")
            .then(function (r) { return r.ok ? r.json() : []; })
            .then(function (items) {
                historyList.textContent = "";
                if (!items.length) {
                    var empty = document.createElement("div");
                    empty.className = "nb-empty";
                    empty.textContent = "Chưa có báo cáo nào được lưu. Hãy quét thử một văn bản!";
                    historyList.appendChild(empty);
                    return;
                }
                items.forEach(function (item) {
                    var row = document.createElement("article");
                    row.className = "nb-history-item";

                    var scoreBox = document.createElement("div");
                    scoreBox.className = "nb-history-score " + scoreBandClass(item.overall_score);
                    scoreBox.textContent = Number(item.overall_score).toFixed(1);

                    var body = document.createElement("div");
                    body.className = "nb-history-body";

                    var link = document.createElement("a");
                    link.className = "nb-history-link";
                    link.href = "/report/" + item.id;
                    link.textContent = item.source_type === "url"
                        ? item.source
                        : (item.excerpt || item.source || ("Báo cáo #" + item.id));

                    var dt = new Date(/Z|[+-]\d\d:\d\d$/.test(item.created_at) ? item.created_at : item.created_at + "Z");
                    var metaLine = document.createElement("div");
                    metaLine.className = "nb-history-meta";
                    metaLine.textContent =
                        item.word_count.toLocaleString("vi-VN") + " từ · " +
                        item.engines_flagged + "/" + item.engines_total + " gắn cờ · " +
                        dt.toLocaleString("vi-VN");

                    body.appendChild(link);
                    body.appendChild(metaLine);

                    var delBtn = document.createElement("button");
                    delBtn.type = "button";
                    delBtn.className = "nb-btn nb-btn--neutral nb-btn--sm";
                    delBtn.textContent = "Xóa";
                    delBtn.addEventListener("click", function () {
                        delBtn.disabled = true;
                        fetch("/api/local/history/" + item.id, { method: "DELETE" })
                            .then(function (r) {
                                if (!r.ok) throw new Error();
                                row.remove();
                                if (window.nbUI) window.nbUI.toast("Đã xóa báo cáo #" + item.id);
                                if (!historyList.children.length) loadHistory();
                            })
                            .catch(function () {
                                delBtn.disabled = false;
                                if (window.nbUI) window.nbUI.toast("Không xóa được báo cáo.");
                            });
                    });

                    row.appendChild(scoreBox);
                    row.appendChild(body);
                    row.appendChild(delBtn);
                    historyList.appendChild(row);
                });
            })
            .catch(function () {
                historyList.innerHTML = '<div class="nb-empty">Không thể tải lịch sử cục bộ.</div>';
            });
    }

    if (historyRefresh) {
        historyRefresh.addEventListener("click", loadHistory);
    }

    selectTab("text", false);
})();
