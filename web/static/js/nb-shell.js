// Slop-Check 9000 — Neo-Brutalism Shell (Modal, Toast & Local GPU/VRAM HUD)
(function () {
    const toastEl = document.getElementById("nb-toast");
    let toastTimer = null;
    let activeModal = null;
    let returnFocusEl = null;

    function openModal(el, trigger) {
        if (!el) return;
        activeModal = el;
        returnFocusEl = trigger || document.activeElement;
        el.hidden = false;
        const focusable = el.querySelector("button, [href], input, [tabindex]:not([tabindex='-1'])");
        if (focusable) focusable.focus();
    }

    function closeModal(el) {
        const target = el || activeModal;
        if (!target) return;
        target.hidden = true;
        if (target === activeModal) activeModal = null;
        if (returnFocusEl && typeof returnFocusEl.focus === "function") {
            returnFocusEl.focus();
            returnFocusEl = null;
        }
    }

    function toast(message, durationMs = 2600) {
        if (!toastEl) return;
        toastEl.textContent = message;
        toastEl.hidden = false;
        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => {
            toastEl.hidden = true;
        }, durationMs);
    }

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && activeModal && !activeModal.hidden) {
            const cancelBtn = activeModal.querySelector("#queue-cancel, #shutdown-cancel");
            if (cancelBtn && !cancelBtn.disabled && !cancelBtn.hidden) cancelBtn.click();
            else if (activeModal.id !== "shutdown-overlay") closeModal(activeModal);
        }
    });

    window.nbUI = { openModal, closeModal, toast };

    // Local desktop GPU / VRAM HUD + Sleep/Wake GPU + Full Shutdown control
    const hudEl = document.getElementById("gpu-hud");
    const hudText = document.getElementById("gpu-hud-text");
    const hudFill = document.getElementById("gpu-hud-fill");
    const sleepBtn = document.getElementById("gpu-sleep-btn");
    const stopBtn = document.getElementById("server-stop-btn");

    if (document.body.dataset.localMode === "1" && hudText && hudFill && sleepBtn) {
        let sleeping = false;
        let stopped = false;
        let pollTimer = null;

        function renderStatus(d) {
            if (stopped) return;
            sleeping = Boolean(d.sleeping);
            const total = d.vram_total_mb || 0;
            const used = d.vram_used_mb || 0;
            const pct = total > 0 ? Math.min(100, Math.round((used / total) * 100)) : 0;
            const langTag = d.active_lang ? ` · ${String(d.active_lang).toUpperCase()}` : "";

            if (d.preloading) {
                const loaded = typeof d.preload_done === "number" ? d.preload_done : Math.min(d.engines_loaded, d.preload_total);
                const cur = d.preload_current ? ` · ${d.preload_current}` : "";
                hudText.textContent = `Nạp ${loaded}/${d.preload_total}${cur}`;
            } else if (sleeping) {
                hudText.textContent = `GPU ngủ · ${(used / 1024).toFixed(2)}G`;
            } else if (d.device === "cuda" && total > 0) {
                hudText.textContent = `VRAM ${(used / 1024).toFixed(1)}/${(total / 1024).toFixed(1)}G${langTag}`;
            } else {
                hudText.textContent = `CPU · ${d.engines_loaded} model`;
            }

            if (hudEl) {
                const parts = [];
                if (d.gpu_name) parts.push(`${d.gpu_name} (${d.dtype})`);
                if (total > 0) parts.push(`VRAM ${used}/${total} MiB (trống ${d.vram_free_mb || 0} MiB)`);
                if (d.active_lang) parts.push(`Nhóm GPU: ${String(d.active_lang).toUpperCase()}`);
                parts.push(`Engine đã sẵn sàng: ${d.engines_loaded}`);
                hudEl.title = parts.join(" · ");
            }

            hudFill.style.width = `${pct}%`;
            hudFill.classList.toggle("nb-hud__fill--warn", pct >= 70 && pct < 88);
            hudFill.classList.toggle("nb-hud__fill--high", pct >= 88);

            sleepBtn.disabled = Boolean(d.preloading);
            sleepBtn.textContent = sleeping ? "Đánh thức GPU" : "Ngủ GPU";
        }

        async function pollStatus() {
            if (stopped) return;
            try {
                const resp = await fetch("/api/local/status", { cache: "no-store" });
                if (!resp.ok) return;
                const d = await resp.json();
                renderStatus(d);
                clearTimeout(pollTimer);
                pollTimer = setTimeout(pollStatus, d.preloading ? 1200 : 12000);
            } catch {
                if (stopped) return;
                clearTimeout(pollTimer);
                pollTimer = setTimeout(pollStatus, 15000);
            }
        }

        window.nbUI.refreshHud = pollStatus;
        document.addEventListener("visibilitychange", () => {
            if (!document.hidden && !stopped) pollStatus();
        });

        sleepBtn.addEventListener("click", async () => {
            sleepBtn.disabled = true;
            try {
                if (sleeping) {
                    const resp = await fetch("/api/local/vram/warmup", { method: "POST" });
                    if (resp.ok) toast("Đang nạp lại các model lên GPU…");
                } else {
                    const resp = await fetch("/api/local/vram/unload", { method: "POST" });
                    if (resp.ok) {
                        const d = await resp.json();
                        toast(`Đã giải phóng ${d.unloaded} model khỏi VRAM.`);
                    }
                }
            } catch {
                toast("Không thể kết nối tới server cục bộ.");
            } finally {
                pollStatus();
            }
        });

        // Full memory release & background process termination
        const shutdownOverlay = document.getElementById("shutdown-overlay");
        const shutdownBadge = document.getElementById("shutdown-badge");
        const shutdownTitle = document.getElementById("shutdown-title");
        const shutdownDesc = document.getElementById("shutdown-desc");
        const shutdownStatus = document.getElementById("shutdown-status");
        const shutdownCancel = document.getElementById("shutdown-cancel");
        const shutdownConfirm = document.getElementById("shutdown-confirm");
        const shutdownCloseTab = document.getElementById("shutdown-close-tab");

        async function verifyServerStopped() {
            for (let i = 0; i < 14; i++) {
                await new Promise((r) => setTimeout(r, 350));
                try {
                    const ctrl = new AbortController();
                    const t = setTimeout(() => ctrl.abort(), 500);
                    await fetch("/health", { cache: "no-store", signal: ctrl.signal });
                    clearTimeout(t);
                } catch {
                    return true;
                }
            }
            return false;
        }

        if (stopBtn && shutdownOverlay && shutdownCancel && shutdownConfirm) {
            stopBtn.addEventListener("click", () => {
                openModal(shutdownOverlay, stopBtn);
            });

            shutdownCancel.addEventListener("click", () => {
                closeModal(shutdownOverlay);
            });

            if (shutdownCloseTab) {
                shutdownCloseTab.addEventListener("click", () => {
                    window.close();
                    if (shutdownStatus) {
                        shutdownStatus.textContent = "Trình duyệt không cho script tự đóng tab — bạn có thể bấm Ctrl+W để đóng tab an toàn.";
                        shutdownStatus.hidden = false;
                    }
                });
            }

            shutdownConfirm.addEventListener("click", async () => {
                stopped = true;
                clearTimeout(pollTimer);
                sleepBtn.disabled = true;
                stopBtn.disabled = true;
                shutdownCancel.disabled = true;
                shutdownConfirm.disabled = true;
                shutdownConfirm.textContent = "Đang tắt…";

                if (shutdownStatus) {
                    shutdownStatus.textContent = "Đang giải phóng model khỏi VRAM/RAM và dừng tiến trình ngầm…";
                    shutdownStatus.hidden = false;
                }

                let pid = "?";
                let unloaded = 0;
                try {
                    const resp = await fetch("/api/local/shutdown", { method: "POST" });
                    if (resp.ok) {
                        const d = await resp.json();
                        pid = d.pid || "?";
                        unloaded = d.unloaded || 0;
                    }
                } catch {
                    // Server may already have closed the connection while shutting down.
                }

                const isDead = await verifyServerStopped();
                hudFill.style.width = "0%";
                hudFill.classList.remove("nb-hud__fill--warn", "nb-hud__fill--high");

                if (isDead) {
                    hudText.textContent = "Server đã tắt";
                    if (shutdownBadge) {
                        shutdownBadge.className = "nb-badge nb-badge--clean nb-badge--mono";
                        shutdownBadge.textContent = "ĐÃ TẮT HOÀN TOÀN";
                    }
                    if (shutdownTitle) shutdownTitle.textContent = "Tiến trình ngầm đã dừng";
                    if (shutdownDesc) {
                        shutdownDesc.textContent = `Đã giải phóng ${unloaded} model khỏi bộ nhớ và xác nhận tiến trình (PID ${pid}) đã kết thúc hoàn toàn.`;
                    }
                    if (shutdownStatus) {
                        shutdownStatus.textContent = "Cổng cục bộ đã đóng — không còn tiến trình nào chạy ngầm. Bạn có thể đóng tab này.";
                        shutdownStatus.hidden = false;
                    }
                    shutdownCancel.hidden = true;
                    shutdownConfirm.hidden = true;
                    if (shutdownCloseTab) {
                        shutdownCloseTab.hidden = false;
                        shutdownCloseTab.focus();
                    }
                } else {
                    stopped = false;
                    stopBtn.disabled = false;
                    shutdownCancel.disabled = false;
                    shutdownConfirm.disabled = false;
                    shutdownConfirm.textContent = "Thử tắt lại";
                    if (shutdownStatus) {
                        shutdownStatus.textContent = `Tiến trình (PID ${pid}) vẫn đang phản hồi. Hãy thử lại hoặc chạy: slop-check-9000 --stop`;
                        shutdownStatus.hidden = false;
                    }
                    pollStatus();
                }
            });
        }

        pollStatus();
    }
})();
