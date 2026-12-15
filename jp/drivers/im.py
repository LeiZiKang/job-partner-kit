"""Optional mobile fallback driver powered by `iphone-mirror-use` (https://github.com/LeiZiKang/iphone-mirror-use).

Operates macOS iPhone Mirroring in the background without moving the cursor or stealing window focus.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
from pathlib import Path
from typing import Any

MIRROR_BIN = os.environ.get("JP_MIRROR_BIN", "mirror-use")


def screenshot(out_path: Path) -> dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        [MIRROR_BIN, "-a", "iphone-mirroring", "screenshot"],
        capture_output=True,
        text=True,
        timeout=20,
    )
    data = json.loads(res.stdout)
    out_path.write_bytes(base64.b64decode(data["base64"]))
    return {
        "path": str(out_path),
        "width": data.get("windowWidth"),
        "height": data.get("windowHeight"),
        "focusStolen": data.get("focusStolen"),
    }


def click(x: int, y: int) -> str:
    x = max(12, min(368, int(x)))
    y = max(62, min(796, int(y)))
    res = subprocess.run(
        [MIRROR_BIN, "-a", "iphone-mirroring", "click", str(x), str(y)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    return (res.stdout + res.stderr).strip()


def scroll(direction: str = "down", steps: int = 12) -> str:
    res = subprocess.run(
        [MIRROR_BIN, "-a", "iphone-mirroring", "scroll", direction, "--steps", str(steps)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    return (res.stdout + res.stderr).strip()
