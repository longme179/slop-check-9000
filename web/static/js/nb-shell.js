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
            const cancelBtn = activeModal.querySelector("#queue-cancel");
            if (cancelBtn) cancelBtn.click();
            else closeModal(activeModal);
        }
    });

    window.nbUI = { openModal, closeModal, toast };

    // Local desktop GPU / VRAM HUD + Sleep/Wake GPU control
    const hudText = document.getElementById("gpu-hud-text");
    const hudFill = document.getElementById("gpu-hud-fill");
    const sleepBtn = document.getElementById("gpu-sleep-btn");

    if (document.body.dataset.localMode === "1" && hudText && hudFill && sleepBtn) {
        let sleeping = false;
        let pollTimer = null;

        function renderStatus(d) {
            sleeping = Boolean(d.sleeping);
            const total = d.vram_total_mb || 0;
            const used = d.vram_used_mb || 0;
            const pct = total > 0 ? Math.min(100, Math.round((used / total) * 100)) : 0;

            if (d.preloading) {
                const loaded = typeof d.preload_done === "number" ? d.preload_done : Math.min(d.engines_loaded, d.preload_total);
                hudText.textContent = `Nạp ${loaded}/${d.preload_total} · ${(used / 1024).toFixed(1)}G`;
            } else if (sleeping) {
                hudText.textContent = `GPU ngủ · ${(used / 1024).toFixed(2)}G`;
            } else if (d.device === "cuda" && total > 0) {
                hudText.textContent = `VRAM ${(used / 1024).toFixed(1)}/${(total / 1024).toFixed(1)}G`;
            } else {
                hudText.textContent = `CPU · ${d.engines_loaded} model`;
            }

            hudFill.style.width = `${pct}%`;
            hudFill.classList.toggle("nb-hud__fill--warn", pct >= 70 && pct < 88);
            hudFill.classList.toggle("nb-hud__fill--high", pct >= 88);

            sleepBtn.disabled = Boolean(d.preloading);
            sleepBtn.textContent = sleeping ? "Đánh thức GPU" : "Ngủ GPU";
        }

        async function pollStatus() {
            try {
                const resp = await fetch("/api/local/status");
                if (!resp.ok) return;
                const d = await resp.json();
                renderStatus(d);
                clearTimeout(pollTimer);
                pollTimer = setTimeout(pollStatus, d.preloading ? 2000 : 12000);
            } catch {
                clearTimeout(pollTimer);
                pollTimer = setTimeout(pollStatus, 15000);
            }
        }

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

        pollStatus();
    }
})();
