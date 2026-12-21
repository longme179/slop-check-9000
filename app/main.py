import asyncio
import logging
import os
from contextlib import asynccontextmanager

# Pin the main thread to the heavy CPUs first, so every thread started from
# here on (torch, executors) inherits that mask and the fast model keeps its own
# CPUs (SLOPCHECK_FAST_RESERVED_CPUS, app/cpu_reservation.py).
from app import cpu_reservation

cpu_reservation.apply()

# Auto-detect hardware and configure before any model loading.
# Explicit env vars (e.g. for production) always override autoconfig.
from app.autoconfig import format_banner, get_device, run_autoconfig

_hw, _profile, _config = run_autoconfig()

import torch

torch.set_num_threads(int(os.getenv("SLOPCHECK_TORCH_THREADS", "1")))
torch.set_num_interop_threads(1)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import fast_first
from app.analyzer import (
    FAST_QUEUE,
    _max_fast,
    _max_full,
    _max_short,
    _max_snippet,
    get_engine_list,
    shutdown_analyzer,
    warm_fast_onnx,
)
from app.config import FIRST_PARTY_ORIGINS, STATIC_DIR, TEMPLATES_DIR
from app.database import (
    REPORT_RETENTION_DAYS,
    check_database_health,
    init_database,
    purge_expired_reports,
    purge_invalid_cached_reports,
)
from app.device_manager import get_active_gpu_language
from app.direct_quota import DirectQuotaMiddleware
from app.engine_status import get_health_summary, mark_failed, mark_loaded
from app.queue_manager import QueueManager
from app.routes.api import router as api_router
from app.routes.local import router as local_router
from app.routes.queue import router as queue_router
from app.routes.web import router as web_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("sloptotal")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler for startup and shutdown."""
    print(format_banner(_hw, _profile, _config))
    log.info(f"Starting Slop-Check 9000 (profile={_profile}, device={get_device()})...")
    write_pid_file()
    await init_database()
    purged = await purge_invalid_cached_reports()
    if purged:
        log.info(f"Purged {purged} stale cached report(s) with engine load failures")

    # Enforce the configured retention window (no-op when SLOPCHECK_RETENTION_DAYS=0), at boot and daily.
    expired = await purge_expired_reports()
    if expired:
        log.info(f"Purged {expired} report(s) older than {REPORT_RETENTION_DAYS} days")
    retention_task = asyncio.create_task(_retention_loop())

    _preload_models()
    warm_fast_onnx()

    queue_manager = QueueManager(
        max_snippet=_max_snippet,
        max_quick=_max_snippet,
        max_full=_max_full,
        max_short=_max_short,
        max_fast=_max_fast,
        fast_queue=FAST_QUEUE,
    )
    await queue_manager.start()
    app.state.queue_manager = queue_manager
    fast_first.attach(queue_manager)

    log.info("Slop-Check 9000 started")
    yield
    log.info("Shutting down Slop-Check 9000...")
    cancel_preload()
    retention_task.cancel()
    await queue_manager.stop()
    fast_first.shutdown()
    shutdown_analyzer()
    cleanup_pid_file()
    log.info("Slop-Check 9000 shutdown complete")


app = FastAPI(
    title="Slop-Check 9000",
    description="Local AI text detector",
    docs_url=None,
    lifespan=lifespan,
)


_DOCS_BACK_BAR = """
<style>
  .sc-docs-bar {
    position: sticky;
    top: 0;
    z-index: 100;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 12px 20px;
    background: #ffffff;
    border-bottom: 4px solid #000000;
    font-family: 'Be Vietnam Pro', 'Inter', system-ui, sans-serif;
  }
  .sc-docs-bar__left {
    display: inline-flex;
    align-items: center;
    gap: 12px;
  }
  .sc-docs-bar__back {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 8px 14px;
    background: #facc00;
    color: #000000;
    text-decoration: none;
    font-size: 14px;
    font-weight: 700;
    border: 2px solid #000000;
    border-radius: 5px;
    box-shadow: 3px 3px 0 0 #000000;
    transition: transform 120ms ease, box-shadow 120ms ease;
  }
  .sc-docs-bar__back:hover {
    transform: translate(3px, 3px);
    box-shadow: none;
  }
  .sc-docs-bar__brand {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-weight: 800;
    font-size: 15px;
    color: #000000;
    text-transform: uppercase;
  }
</style>
<div class="sc-docs-bar">
  <div class="sc-docs-bar__left">
    <a class="sc-docs-bar__back" href="/">← Quay lại Slop-Check 9000</a>
  </div>
  <span class="sc-docs-bar__brand">
    <img src="/static/logo-app.svg" alt="" width="28" height="28">
    API Documentation
  </span>
</div>
"""


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui() -> HTMLResponse:
    """Swagger UI with a sticky Neo-Brutalist button to return to the web app."""
    resp = get_swagger_ui_html(
        openapi_url=app.openapi_url or "/openapi.json",
        title="API — Slop-Check 9000",
        swagger_favicon_url="/static/favicon.svg",
    )
    html = bytes(resp.body).decode("utf-8").replace("<body>", f"<body>{_DOCS_BACK_BAR}", 1)
    return HTMLResponse(content=html)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=FIRST_PARTY_ORIGINS,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)
app.add_middleware(DirectQuotaMiddleware)

def _asset_url(path: str) -> str:
    """Append file mtime query string so browsers never serve stale CSS/JS after updates."""
    try:
        mtime = int((STATIC_DIR / path).stat().st_mtime)
        return f"/static/{path}?v={mtime}"
    except OSError:
        return f"/static/{path}"


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
_templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
_templates.env.globals["asset_url"] = _asset_url
app.state.templates = _templates
app.state.queue_manager = None  # set in lifespan

# Include routers
app.include_router(web_router)
app.include_router(api_router)
app.include_router(local_router)
app.include_router(queue_router)


async def _retention_loop():
    """Re-run the retention purge once a day for as long as the app is up.

    A cron entry on the host would not survive a container rebuild, and this
    process is already long-lived, so the schedule lives here. Errors are logged
    and swallowed: a failed purge must never take the API down.
    """
    while True:
        try:
            await asyncio.sleep(24 * 60 * 60)
            expired = await purge_expired_reports()
            if expired:
                log.info(
                    f"Purged {expired} report(s) older than {REPORT_RETENTION_DAYS} days"
                )
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning(f"Retention purge failed: {e}")


import threading as _threading

_preload_active = False
_preload_done = 0
_preload_total = 6
_preload_current: str | None = None
_preload_cancel = _threading.Event()


def cancel_preload() -> None:
    """Signal any in-progress background model preloading thread to stop."""
    _preload_cancel.set()


def write_pid_file() -> None:
    """Record this process PID into SLOPCHECK_PID_FILE when launched as a daemon."""
    pid_path = os.getenv("SLOPCHECK_PID_FILE", "").strip()
    if not pid_path:
        return
    try:
        os.makedirs(os.path.dirname(pid_path), exist_ok=True)
        with open(pid_path, "w", encoding="utf-8") as fh:
            fh.write(f"{os.getpid()}\n")
    except OSError:
        pass


def cleanup_pid_file() -> None:
    """Remove SLOPCHECK_PID_FILE if it belongs to this process."""
    pid_path = os.getenv("SLOPCHECK_PID_FILE", "").strip()
    if not pid_path:
        return
    try:
        with open(pid_path, encoding="utf-8") as fh:
            recorded = fh.read().strip()
        if recorded == str(os.getpid()):
            os.remove(pid_path)
    except OSError:
        pass


def get_preload_state() -> dict:
    """Return whether background preloading is running and loader progress."""
    return {
        "active": _preload_active,
        "done": _preload_done,
        "total": _preload_total,
        "current": _preload_current,
    }


def trigger_preload() -> bool:
    """Start background preloading if not already running."""
    if _preload_active:
        return False
    _preload_models()
    return True


def _preload_models():
    """Preload ML models in background thread."""
    global _preload_active, _preload_done, _preload_total, _preload_current
    if _preload_active:
        return
    _preload_cancel.clear()
    _preload_active = True
    _preload_done = 0
    _preload_current = None

    def _preload():
        global _preload_active, _preload_done, _preload_total, _preload_current
        try:
            # Shared EN+VI core loads first (~2.9 GB VRAM + 0 MB ONNX CPU).
            # EN-only loaders run last and are skipped if a Vietnamese scan already claimed GPU.
            slm_keys = ("modern_binoculars", "fast_detectgpt", "lastde")
            loaders = [
                (
                    "Gradient DeBERTa",
                    "Gradient",
                    "app.engines.classifier_gradient",
                    "_load_model",
                    None,
                    ("classifier_gradient",),
                ),
                (
                    "Multilingual mmBERT",
                    "mmBERT",
                    "app.engines.classifier_mmbert",
                    "_load_model",
                    None,
                    ("classifier_mmbert",),
                ),
                (
                    "Qwen2.5-0.5B Observer",
                    "Qwen2.5 obs",
                    "app.engines.slm_cache",
                    "_load_obs_model",
                    None,
                    (),
                ),
                (
                    "Qwen2.5-0.5B-Instruct Performer",
                    "Qwen2.5 perf",
                    "app.engines.slm_cache",
                    "_load_perf_model",
                    None,
                    slm_keys,
                ),
                (
                    "Voi UltraBERT-380M",
                    "Voi 380M",
                    "app.engines.classifier_voi",
                    "_load_model",
                    "en",
                    ("classifier_voi",),
                ),
                (
                    "Vanguard ModernBERT",
                    "Vanguard",
                    "app.engines.classifier_vanguard",
                    "_load_model",
                    "en",
                    ("classifier_vanguard",),
                ),
            ]
            _preload_total = len(loaders)

            import importlib

            slm_obs_failed = False
            for name, short_name, module_path, func_name, lang_group, status_keys in loaders:
                if _preload_cancel.is_set():
                    log.info("Model preloading cancelled")
                    break
                if lang_group == "en" and get_active_gpu_language() == "vi":
                    log.info(
                        f"Skipping {name} preload — Vietnamese models are active on GPU"
                    )
                    _preload_done += 1
                    continue
                _preload_current = short_name
                try:
                    mod = importlib.import_module(module_path)
                    getattr(mod, func_name)()
                    if _preload_cancel.is_set():
                        log.info("Model preloading cancelled during load")
                        break
                    if not (func_name == "_load_perf_model" and slm_obs_failed):
                        for key in status_keys:
                            mark_loaded(key)
                    _preload_done += 1
                    log.info(f"Preloaded {name}")
                except Exception as e:
                    if func_name == "_load_obs_model":
                        slm_obs_failed = True
                        for key in slm_keys:
                            mark_failed(key, e)
                    else:
                        for key in status_keys:
                            mark_failed(key, e)
                    _preload_done += 1
                    log.warning(f"{name} preload failed: {e}")

            if not _preload_cancel.is_set():
                log.info("Model preloading complete — engines ready")
        finally:
            _preload_current = None
            _preload_active = False

    _threading.Thread(target=_preload, daemon=True).start()


@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    db_health = await check_database_health()
    resp = {
        "status": "healthy" if db_health["status"] == "healthy" else "degraded",
        "database": db_health,
        "engines": {
            "total": len(get_engine_list()),
            **get_health_summary(),
        },
    }
    if app.state.queue_manager:
        resp["queue"] = app.state.queue_manager.queue_status()
    # Whether web scans start fast-first here (SLOPCHECK_WEB_FAST_FIRST), so
    # the switch can be checked without sending an analysis.
    resp["fast_first"] = fast_first.status()
    return resp


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
