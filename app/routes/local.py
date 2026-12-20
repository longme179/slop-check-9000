"""Local desktop API routes: VRAM HUD, Sleep/Wake GPU, and personal scan history.

Disabled by default (returns 404) unless SLOPTOTAL_LOCAL_MODE=1 is set, so
public deployments never expose local history or GPU controls.
"""

import asyncio
import os

from fastapi import APIRouter, HTTPException

from app.database import delete_report, get_recent_reports
from app.device_manager import get_vram_status, unload_all_models
from app.engine_status import get_health_summary

router = APIRouter(prefix="/api/local", tags=["Local Desktop"])


def _is_local_mode() -> bool:
    return os.getenv("SLOPTOTAL_LOCAL_MODE", "").strip().lower() in {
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
