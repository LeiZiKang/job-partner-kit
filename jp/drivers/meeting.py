"""Bridge to MeetingRecorder Pro CLI (`meetingrecorder-cli`) for post-interview AI audio reviews."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

CLI = Path(os.environ.get("MEETINGRECORDER_CLI", str(Path.home() / ".local/bin/meetingrecorder-cli")))


def list_recordings(limit: int = 8) -> list[dict[str, Any]]:
    if not CLI.exists():
        return []
    res = subprocess.run([str(CLI), "list", "--limit", str(limit), "--json"], capture_output=True, text=True, timeout=15)
    if res.returncode != 0:
        return []
    data = json.loads(res.stdout)
    return data if isinstance(data, list) else data.get("recordings", data.get("items", []))


def export_for_ai(recording_id: str, out_dir: Path) -> dict[str, Any]:
    """Export mixed dual-track audio under 95MB for native AI listening (falls back to 64kbps AAC)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        [str(CLI), "export-audio", recording_id, "--track", "mixed", "--preset", "ai", "--json"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if res.returncode == 0 and res.stdout.strip().startswith("{"):
        return json.loads(res.stdout)

    res2 = subprocess.run(
        [str(CLI), "export-audio", recording_id, "--track", "mixed", "--json"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    res2.check_returncode()
    info = json.loads(res2.stdout)
    src = Path(info.get("outputPath") or info.get("path") or "")
    size_mb = src.stat().st_size / (1024 * 1024) if src.exists() else 0
    if size_mb <= 95:
        return {"path": str(src), "sizeMB": round(size_mb, 2), "reencoded": False}

    dst = out_dir / f"{recording_id}-ai64k.m4a"
    subprocess.run(
        ["afconvert", "-f", "m4af", "-d", "aac", "-b", "64000", str(src), str(dst)],
        check=True,
        capture_output=True,
        timeout=120,
    )
    return {
        "path": str(dst),
        "sizeMB": round(dst.stat().st_size / (1024 * 1024), 2),
        "reencoded": True,
        "sourceMB": round(size_mb, 2),
    }
