"""Diagnostics endpoints for crash/error logging (H3).

Local-first, no fabricated telemetry backend. Crashes are appended as JSONL
to ~/.voltengine/crash-log.jsonl with rotation at ~1MB.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])


CRASH_LOG_DIR = Path.home() / ".voltengine"
CRASH_LOG_FILE = CRASH_LOG_DIR / "crash-log.jsonl"
CRASH_LOG_MAX_SIZE = 1_000_000  # ~1MB
CRASH_LOG_ROTATE_SUFFIX = ".1"


def _ensure_crash_log_dir() -> None:
    """Ensure the crash log directory exists."""
    CRASH_LOG_DIR.mkdir(parents=True, exist_ok=True)


def _rotate_crash_log() -> None:
    """Rotate crash log if it exceeds max size."""
    if CRASH_LOG_FILE.exists() and CRASH_LOG_FILE.stat().st_size > CRASH_LOG_MAX_SIZE:
        rotated = CRASH_LOG_FILE.with_suffix(CRASH_LOG_ROTATE_SUFFIX)
        if rotated.exists():
            rotated.unlink()
        CRASH_LOG_FILE.rename(rotated)


def _append_crash_log(entry: dict[str, Any]) -> None:
    """Append a crash entry to the JSONL log file."""
    _ensure_crash_log_dir()
    # Check rotation before writing (approximate size of new entry)
    entry_size = len(json.dumps(entry, ensure_ascii=False)) + 1  # +1 for newline
    if CRASH_LOG_FILE.exists() and CRASH_LOG_FILE.stat().st_size + entry_size > CRASH_LOG_MAX_SIZE:
        _rotate_crash_log()
    with CRASH_LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _read_crash_log(limit: int = 20) -> list[dict[str, Any]]:
    """Read the last N entries from the crash log."""
    if not CRASH_LOG_FILE.exists():
        return []
    entries = []
    with CRASH_LOG_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return entries[-limit:]


@router.post("/crash")
async def post_crash(request: Request) -> dict[str, str]:
    """Append a crash/error entry to the local log.

    Body: {source, message, stack?, context?}
    - source: "web" | "desktop" | "api" | "mcp"
    - message: error message string
    - stack: optional stack trace
    - context: optional additional context dict
    """
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    source = body.get("source")
    message = body.get("message")
    if not source or not message:
        raise HTTPException(status_code=400, detail="source and message are required")

    entry = {
        "ts": time.time(),
        "source": source,
        "message": message,
        "stack": body.get("stack"),
        "context": body.get("context"),
    }
    _append_crash_log(entry)
    return {"status": "ok"}


@router.get("/crash")
async def get_crash(limit: int = Query(20, ge=1, le=1000)) -> list[dict[str, Any]]:
    """Return the last N crash log entries (newest last)."""
    return _read_crash_log(limit=limit)
