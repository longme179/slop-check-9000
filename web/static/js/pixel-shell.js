import {
    closeSdvModal,
    initSdvButtons,
    initSdvModals,
    initSdvTabs,
    openSdvModal,
    showSdvToast,
} from "/static/vendor/stardew-ui/src/components/stardew-ui.js";

// Initialize stardew-ui interactions strictly without sound effects.
initSdvTabs();
initSdvButtons();
initSdvModals();

const toastEl = document.getElementById("sdv-toast");

window.sdvUI = {
    openModal(el, trigger) {
        openSdvModal(el, trigger);
    },
    closeModal(el) {
        closeSdvModal(el);
    },
    toast(message, durationMs = 2600) {
        showSdvToast(toastEl, message, durationMs);
    },
};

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
            hudText.textContent = `Đang nạp ${d.engines_loaded}/${d.preload_total} · ${(used / 1024).toFixed(1)}G`;
        } else if (sleeping) {
            hudText.textContent = `GPU đang ngủ · ${(used / 1024).toFixed(2)}G`;
        } else if (d.device === "cuda" && total > 0) {
            hudText.textContent = `VRAM ${(used / 1024).toFixed(1)}/${(total / 1024).toFixed(1)}G (${d.dtype})`;
        } else {
            hudText.textContent = `CPU · ${d.engines_loaded} model`;
        }

        hudFill.style.width = `${pct}%`;
        hudFill.classList.toggle("sc-hud__fill--warn", pct >= 70 && pct < 88);
        hudFill.classList.toggle("sc-hud__fill--high", pct >= 88);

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
                if (resp.ok) {
                    window.sdvUI.toast("Đang nạp lại các model lên GPU…");
                }
            } else {
                const resp = await fetch("/api/local/vram/unload", { method: "POST" });
                if (resp.ok) {
                    const d = await resp.json();
                    window.sdvUI.toast(`Đã giải phóng ${d.unloaded} model khỏi VRAM.`);
                }
            }
        } catch {
            window.sdvUI.toast("Không thể kết nối tới server cục bộ.");
        } finally {
            pollStatus();
        }
    });

    pollStatus();
}
