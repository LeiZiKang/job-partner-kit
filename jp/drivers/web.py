"""Unified Web-First browser driver (Ego Browser / Node.js ESM bridge).

Protocol:
1. Acquire platform mutex locks in state/lock.json (released in finally).
2. Prepend `const ARGS = <json>;` to the target ESM script and pipe to `ego-browser nodejs`.
3. Parse the last `JP_RESULT <json>` line from stdout.
"""
from __future__ import annotations

import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .. import ROOT
from ..db import set_lock, today_local

WEB_DIR = ROOT / "jp/web"
EVIDENCE_ROOT = ROOT / "state/evidence"
BROWSER_BIN = os.environ.get("JP_BROWSER_BIN", "ego-browser")


@contextmanager
def _hold_locks(platforms: list[str], note: str) -> Iterator[None]:
    acquired: list[str] = []
    try:
        for plat in platforms:
            set_lock(plat, "agent", note, release=False)
            acquired.append(plat)
        yield
    finally:
        for plat in acquired:
            try:
                set_lock(plat, "", "", release=True)
            except Exception:
                pass


def _run_mjs(script_name: str, args: dict[str, Any], timeout: int = 90) -> dict[str, Any]:
    path = WEB_DIR / script_name
    if not path.exists():
        return {"ok": False, "error": f"Missing {path}"}
    header = f"const ARGS = {json.dumps(args, ensure_ascii=False)};\n"
    script = header + path.read_text(encoding="utf-8")
    try:
        res = subprocess.run(
            [BROWSER_BIN, "nodejs"],
            input=script,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except FileNotFoundError:
        return {"ok": False, "error": f"Browser runtime '{BROWSER_BIN}' not found in PATH"}
    combined = (res.stdout or "") + "\n" + (res.stderr or "")
    for line in reversed(combined.splitlines()):
        if line.startswith("JP_RESULT "):
            return json.loads(line[len("JP_RESULT ") :])
    return {
        "ok": False,
        "rc": res.returncode,
        "raw_stdout": res.stdout[-500:],
        "stderr": res.stderr[-300:],
    }


def default_evidence_path(platform: str, slug: str) -> Path:
    d = EVIDENCE_ROOT / today_local()
    d.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in slug).strip("-") or "shot"
    return d / f"{platform}-web-{safe}.png"


def run_inbox(platforms: list[str] | None = None) -> dict[str, Any]:
    plats = [p.strip().lower() for p in (platforms or ["maimai", "liepin", "boss", "linkedin"]) if p.strip()]
    with _hold_locks(plats, note="jp-cli inbox"):
        return _run_mjs("inbox.mjs", {"platforms": plats}, timeout=110)


def web_read(platform: str, contact: str, slug: str = "") -> dict[str, Any]:
    plat = platform.lower().strip()
    script_map = {"maimai": "maimai_act.mjs", "liepin": "liepin_act.mjs"}
    if plat not in script_map:
        return {"ok": False, "error": f"Unsupported web_read platform: {plat} (use maimai|liepin)"}
    ev = str(default_evidence_path(plat, slug or f"read-{contact[:12]}")) if slug else ""
    with _hold_locks([plat], note=f"web-read {contact}"):
        return _run_mjs(script_map[plat], {"mode": "read", "contact": contact, "evidencePath": ev}, timeout=75)


def web_reply(
    platform: str,
    contact: str,
    msg: str,
    accept: bool = False,
    slug: str = "",
    dedupe_token: str = "",
    force: bool = False,
) -> dict[str, Any]:
    plat = platform.lower().strip()
    script_map = {"maimai": "maimai_act.mjs", "liepin": "liepin_act.mjs"}
    if plat not in script_map:
        return {"ok": False, "error": f"Unsupported web_reply platform: {plat} (use maimai|liepin)"}
    ev = str(default_evidence_path(plat, slug or contact[:16]))
    args: dict[str, Any] = {
        "mode": "reply",
        "contact": contact,
        "msg": msg,
        "evidencePath": ev,
        "force": force,
    }
    if dedupe_token:
        args["dedupeToken"] = dedupe_token
    if plat == "maimai":
        args["accept"] = accept
    else:
        args["acceptResume"] = accept
    with _hold_locks([plat], note=f"web-reply {contact}"):
        return _run_mjs(script_map[plat], args, timeout=90)
