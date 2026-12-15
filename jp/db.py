"""SQLite SSOT database and platform mutex lock manager (state/jp.db + state/lock.json)."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import DB_PATH, LOCK_PATH, STATE_DIR
from .scorer import check_blocklist, score_job


def now_local() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")


def today_local() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d")


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS applications (
            id TEXT PRIMARY KEY,
            company TEXT NOT NULL,
            role TEXT NOT NULL,
            platform TEXT DEFAULT '',
            city TEXT DEFAULT '',
            pay TEXT DEFAULT '',
            track TEXT DEFAULT '',
            source TEXT DEFAULT '',
            employer TEXT DEFAULT '',
            status TEXT DEFAULT 'submitted',
            character_score INTEGER DEFAULT 50,
            tier TEXT DEFAULT 'C',
            fit_reasons TEXT DEFAULT '',
            job_url TEXT DEFAULT '',
            evidence TEXT DEFAULT '',
            applied_at TEXT DEFAULT '',
            replied_at TEXT DEFAULT '',
            interview_at TEXT DEFAULT '',
            next_action TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            updated_at TEXT DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_app_company ON applications(company);
        CREATE INDEX IF NOT EXISTS idx_app_status ON applications(status);
        CREATE INDEX IF NOT EXISTS idx_app_tier ON applications(tier, character_score DESC);

        CREATE TABLE IF NOT EXISTS interviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            app_id TEXT DEFAULT '',
            company TEXT NOT NULL,
            role TEXT NOT NULL,
            round TEXT NOT NULL,
            interviewer TEXT DEFAULT '',
            scheduled_at TEXT NOT NULL,
            status TEXT DEFAULT 'scheduled',
            prep_path TEXT DEFAULT '',
            recording_id TEXT DEFAULT '',
            review_score REAL,
            review_summary TEXT DEFAULT '',
            created_at TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            at TEXT NOT NULL,
            kind TEXT NOT NULL,
            ref_id TEXT DEFAULT '',
            summary TEXT NOT NULL,
            payload TEXT DEFAULT ''
        );
        """
    )


def log_event(conn: sqlite3.Connection, kind: str, summary: str, ref_id: str = "", payload: Any = None) -> None:
    conn.execute(
        "INSERT INTO events(at, kind, ref_id, summary, payload) VALUES (?, ?, ?, ?, ?)",
        (now_local(), kind, ref_id, summary, json.dumps(payload, ensure_ascii=False) if payload else ""),
    )


def upsert_application(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    sc = score_job(
        company=data.get("company", ""),
        role=data.get("role", ""),
        jd=data.get("notes", ""),
        city=data.get("city", ""),
        pay=data.get("pay", ""),
        employer=data.get("employer", ""),
    )
    score = data.get("character_score") if data.get("character_score") is not None else sc["score"]
    tier = data.get("tier") or sc["tier"]
    reasons = data.get("fit_reasons") or "; ".join(sc["reasons"] + sc["warnings"])
    row = {
        "id": data["id"],
        "company": data["company"],
        "role": data["role"],
        "platform": data.get("platform", ""),
        "city": data.get("city", ""),
        "pay": data.get("pay", ""),
        "track": data.get("track", ""),
        "source": data.get("source", ""),
        "employer": data.get("employer", ""),
        "status": data.get("status", "submitted"),
        "character_score": int(score),
        "tier": tier,
        "fit_reasons": reasons,
        "job_url": data.get("job_url", ""),
        "evidence": data.get("evidence", ""),
        "applied_at": data.get("applied_at") or today_local(),
        "replied_at": data.get("replied_at", ""),
        "interview_at": data.get("interview_at", ""),
        "next_action": data.get("next_action", ""),
        "notes": data.get("notes", ""),
        "updated_at": now_local(),
    }
    conn.execute(
        """
        INSERT INTO applications (
            id, company, role, platform, city, pay, track, source, employer, status,
            character_score, tier, fit_reasons, job_url, evidence, applied_at,
            replied_at, interview_at, next_action, notes, updated_at
        ) VALUES (
            :id, :company, :role, :platform, :city, :pay, :track, :source, :employer, :status,
            :character_score, :tier, :fit_reasons, :job_url, :evidence, :applied_at,
            :replied_at, :interview_at, :next_action, :notes, :updated_at
        )
        ON CONFLICT(id) DO UPDATE SET
            status=excluded.status,
            character_score=excluded.character_score,
            tier=excluded.tier,
            fit_reasons=excluded.fit_reasons,
            replied_at=COALESCE(NULLIF(excluded.replied_at,''), applications.replied_at),
            interview_at=COALESCE(NULLIF(excluded.interview_at,''), applications.interview_at),
            next_action=COALESCE(NULLIF(excluded.next_action,''), applications.next_action),
            notes=COALESCE(NULLIF(excluded.notes,''), applications.notes),
            updated_at=excluded.updated_at
        """,
        row,
    )
    return row


def check_company(conn: sqlite3.Connection, query: str) -> dict[str, Any]:
    block_hits = check_blocklist(query)
    rows = conn.execute(
        """
        SELECT id, company, role, status, tier, character_score, applied_at, replied_at, next_action
        FROM applications
        WHERE lower(company) LIKE ?
        ORDER BY applied_at DESC
        LIMIT 20
        """,
        (f"%{query.strip().lower()}%",),
    ).fetchall()
    return {
        "query": query,
        "blocked": bool(block_hits),
        "block_reasons": block_hits,
        "count": len(rows),
        "matches": [dict(r) for r in rows],
    }


def seed_demo_data(conn: sqlite3.Connection) -> dict[str, int]:
    """Populate fictional sample leads and an interview so users can test the dashboard immediately."""
    samples = [
        {
            "id": "demo-acme-swift",
            "company": "Acme Creative Labs",
            "role": "Senior macOS & AI Product Engineer (SwiftUI / TypeScript)",
            "platform": "direct",
            "city": "Remote",
            "pay": "30k-45k",
            "employer": "direct",
            "status": "interviewing",
            "replied_at": today_local(),
            "next_action": "R2 architecture walkthrough scheduled",
            "notes": "Swift SwiftUI macOS AI Coding productivity tools hybrid remote WLB",
        },
        {
            "id": "demo-northstar-se",
            "company": "Northstar Cloud",
            "role": "Solutions Engineer (SDK & API Integration)",
            "platform": "linkedin",
            "city": "Singapore / Remote",
            "pay": "26k-38k",
            "employer": "direct",
            "status": "replied",
            "replied_at": today_local(),
            "next_action": "Shared portfolio & GitHub; awaiting recruiter slot",
            "notes": "Solutions Engineer SDK developer tools TypeScript public company WLB",
        },
        {
            "id": "demo-grindhouse",
            "company": "Example Hustle Corp",
            "role": "Full-Stack Developer",
            "platform": "job-board",
            "city": "Onsite",
            "pay": "12k-15k",
            "employer": "direct",
            "status": "skipped",
            "next_action": "Auto-filtered by scorer (D-tier)",
            "notes": "996 unpaid overtime early stealth team",
        },
    ]
    inserted = 0
    for item in samples:
        upsert_application(conn, item)
        inserted += 1

    if conn.execute("SELECT COUNT(*) FROM interviews").fetchone()[0] == 0:
        conn.execute(
            """
            INSERT INTO interviews (
                app_id, company, role, round, interviewer, scheduled_at, status,
                prep_path, recording_id, review_score, review_summary, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "demo-acme-swift",
                "Acme Creative Labs",
                "Senior macOS & AI Product Engineer",
                "R1 · Architecture & Product Walkthrough",
                "Hiring Manager",
                f"{today_local()} 15:00",
                "scheduled",
                "",
                "",
                None,
                "Example interview row — link a MeetingRecorder Pro recording_id after the call for AI review.",
                now_local(),
            ),
        )
    log_event(conn, "demo", f"Seeded {inserted} sample applications")
    conn.commit()
    return {"seeded": inserted, "total": conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]}


def read_lock(lock_path: Path = LOCK_PATH) -> dict[str, Any]:
    if not lock_path.exists():
        return {"active": {}}
    try:
        return json.loads(lock_path.read_text(encoding="utf-8"))
    except Exception:
        return {"active": {}}


def set_lock(platform: str, owner: str, note: str, release: bool = False, lock_path: Path = LOCK_PATH) -> dict[str, Any]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    data = read_lock(lock_path)
    active = data.setdefault("active", {})
    if release:
        active.pop(platform, None)
    else:
        active[platform] = {"owner": owner, "note": note, "at": now_local()}
    data["updated_at"] = now_local()
    lock_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data
