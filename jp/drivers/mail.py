"""Configurable dual-email reader & rule-based alert classifier.

Sources:
1. macOS Mail.app account (configurable via JP_MAIL_ACCOUNT env var, default "Exchange", mailbox "Inbox").
2. Optional `gmail` CLI (`gmail readonly search newer_than:<N>d --max <limit>`).

Classifies each message into: interview_or_ats, recruiter_invite, template_rejection, personal_alert, noise.
"""
from __future__ import annotations

import os
import re
import subprocess
from typing import Any


def _classify(sender: str, subject: str) -> str:
    blob = f"{sender} {subject}".lower()
    if any(k in blob for k in ("interview", "面试邀约", "面试通知", "schedule", "calendly", "zoom", "hackerrank", "offer")):
        return "interview_or_ats"
    if any(k in blob for k in ("申请反馈", "application update", "unfortunately", "not moving forward", "遗憾")):
        return "template_rejection"
    if any(k in blob for k in ("billing problem", "payment failed", "security alert", "verification code")):
        return "personal_alert"
    if any(k in blob for k in ("邀您沟通", "发来邀约", "猎头", "recruiter", "hrbp", "talent acquisition")):
        return "recruiter_invite"
    if any(k in blob for k in ("mokahr", "ashby", "greenhouse", "lever", "workday", "smartrecruiters", "application was sent", "application received")):
        return "interview_or_ats"
    return "noise"


def read_apple_mail(limit: int = 12, account: str | None = None, mailbox: str = "Inbox") -> dict[str, Any]:
    acc_name = account or os.environ.get("JP_MAIL_ACCOUNT", "Exchange")
    safe_acc = acc_name.replace('"', '\\"')
    safe_mb = mailbox.replace('"', '\\"')
    script = f'''tell application "Mail"
  set acc to account "{safe_acc}"
  set mb to mailbox "{safe_mb}" of acc
  set maxN to {int(limit)}
  set totalN to count of messages of mb
  if totalN < maxN then set maxN to totalN
  set out to ""
  repeat with i from 1 to maxN
    set m to message i of mb
    set out to out & (date received of m as string) & "\t" & (sender of m) & "\t" & (subject of m) & linefeed
  end repeat
  return out
end tell'''
    try:
        res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=20)
        if res.returncode != 0:
            return {"ok": False, "error": res.stderr.strip()[:240], "items": []}
        items = []
        for line in res.stdout.splitlines():
            parts = line.split("\t", 2)
            if len(parts) < 3:
                continue
            date_s, sender, subject = parts[0].strip(), parts[1].strip(), parts[2].strip()
            items.append({
                "source": "apple_mail",
                "date": date_s,
                "sender": sender,
                "subject": subject,
                "category": _classify(sender, subject),
            })
        return {"ok": True, "count": len(items), "items": items}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200], "items": []}


def read_gmail(days: int = 2, limit: int = 12) -> dict[str, Any]:
    try:
        res = subprocess.run(
            ["gmail", "readonly", "search", f"newer_than:{int(days)}d", "--max", str(int(limit))],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        if res.returncode != 0:
            return {"ok": False, "error": (res.stderr or res.stdout).strip()[:240], "items": []}
        items = []
        for line in res.stdout.splitlines():
            s = line.strip()
            if not s or s.startswith("ID ") or s.startswith("---"):
                continue
            cols = re.split(r"\s{2,}", s)
            if len(cols) >= 3:
                items.append({
                    "source": "gmail",
                    "id": cols[0],
                    "sender": cols[1],
                    "subject": cols[2],
                    "date": cols[3] if len(cols) >= 4 else "",
                    "category": _classify(cols[1], cols[2]),
                })
        return {"ok": True, "count": len(items), "items": items}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200], "items": []}


def sweep_mail(days: int = 2, limit: int = 12) -> dict[str, Any]:
    apple_mail = read_apple_mail(limit=limit)
    gmail = read_gmail(days=days, limit=limit)
    all_items = apple_mail.get("items", []) + gmail.get("items", [])
    highlights = [x for x in all_items if x["category"] != "noise"]
    return {
        "apple_mail_ok": apple_mail.get("ok", False),
        "gmail_ok": gmail.get("ok", False),
        "highlight_count": len(highlights),
        "highlights": highlights,
        "apple_mail": apple_mail,
        "gmail": gmail,
    }
