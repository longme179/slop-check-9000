"""Local desktop API routes: VRAM HUD, Sleep/Wake GPU, and personal scan history.

Disabled by default (returns 404) unless SLOPCHECK_LOCAL_MODE=1 is set, so
public deployments never expose local history or GPU controls.
"""

import asyncio
import logging
import os
import signal
import threading
import time

from fastapi import APIRouter, HTTPException, Request

from app.database import delete_report, get_recent_reports
from app.device_manager import get_vram_status, unload_all_models
from app.engine_status import get_health_summary

log = logging.getLogger("sloptotal.routes.local")
router = APIRouter(prefix="/api/local", tags=["Local Desktop"])
_shutdown_lock = threading.Lock()
_shutting_down = False
_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def _is_local_mode() -> bool:
    return os.getenv("SLOPCHECK_LOCAL_MODE", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def _require_local() -> None:
    if not _is_local_mode():
        raise HTTPException(status_code=404, detail="Local desktop routes are disabled")


@router.get("/status")
async def local_status():
    """Live hardware, VRAM, and model-preload status for the UI HUD."""
    _require_local()
    from app.main import get_preload_state

    summary = get_health_summary()
    vram = get_vram_status()
    preload = get_preload_state()
    return {
        **vram,
        "engines_loaded": summary["loaded"],
        "engines_failed": summary["failed"],
        "preload_done": preload["done"],
        "preload_total": preload["total"],
        "preload_current": preload["current"],
        "preloading": preload["active"],
    }


@router.post("/vram/unload")
async def local_vram_unload():
    """Release all PyTorch models from VRAM & RAM (Sleep GPU)."""
    _require_local()
    return await asyncio.to_thread(unload_all_models)


@router.post("/vram/warmup")
async def local_vram_warmup():
    """Trigger background preloading to wake models back into VRAM."""
    _require_local()
    from app.main import trigger_preload

    started = trigger_preload()
    return {"started": started, **get_vram_status()}


@router.post("/shutdown")
async def local_shutdown(request: Request):
    """Release all VRAM/RAM models and cleanly terminate this background server."""
    global _shutting_down
    _require_local()
    client_host = request.client.host if request.client else ""
    if client_host not in _LOOPBACK_HOSTS:
        raise HTTPException(
            status_code=403, detail="Shutdown is only allowed from localhost"
        )

    pid = os.getpid()
    with _shutdown_lock:
        if _shutting_down:
            return {"shutting_down": True, "pid": pid, "unloaded": 0}
        _shutting_down = True

    from app.main import cancel_preload, cleanup_pid_file

    cancel_preload()
    unload_info = await asyncio.to_thread(unload_all_models)
    cleanup_pid_file()

    def _terminate_process() -> None:
        # Allow the HTTP 200 response to flush before terminating.
        time.sleep(0.18)
        log.info(f"Local shutdown requested — terminating PID {pid}")
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
        # Watchdog: guarantee zero lingering background process if any worker hangs.
        time.sleep(3.0)
        log.warning(f"Force-exiting PID {pid} after graceful shutdown timeout")
        os._exit(0)

    threading.Thread(target=_terminate_process, daemon=True).start()
    return {
        "shutting_down": True,
        "pid": pid,
        "unloaded": unload_info.get("unloaded", 0),
        "vram_used_mb": unload_info.get("vram_used_mb", 0),
    }


@router.get("/history")
async def local_history(limit: int = 30):
    """Return recent local scan reports with IDs and previews."""
    _require_local()
    reports = await get_recent_reports(limit=min(max(1, limit), 100))
    return [
        {
            "id": r.id,
            "source_type": r.source_type,
            "source": r.source,
            "excerpt": (r.text_excerpt or "")[:140],
            "word_count": r.word_count,
            "overall_score": r.overall_score,
            "overall_verdict": r.overall_verdict,
            "engines_flagged": r.engines_flagged,
            "engines_total": r.engines_total,
            "language": r.language,
            "created_at": r.created_at.isoformat(),
        }
        for r in reports
    ]


@router.delete("/history/{report_id}")
async def local_history_delete(report_id: str):
    """Delete a stored report from local SQLite history."""
    _require_local()
    deleted = await delete_report(report_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"deleted": True, "id": report_id}
