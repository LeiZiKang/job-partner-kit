"""Job Partner Kit CLI — lean, JSON-first control plane for AI coding agents."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from . import PERSONA_EXAMPLE_DIR, ROOT
from .board import generate_board
from .db import (
    check_company,
    connect,
    log_event,
    now_local,
    read_lock,
    seed_demo_data,
    set_lock,
    today_local,
    upsert_application,
)
from .drivers import mail, meeting, web
from .scorer import score_job


def _out(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", text.strip()).strip("-")
    return s[:36] or "job"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="jp-cli", description="Job Partner Kit (Character-First, SQLite SSOT)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="Copy persona.example/ to local persona/ (gitignored)")
    sub.add_parser("demo", help="Seed fictional sample data into state/jp.db and build dashboard/index.html")
    sub.add_parser("stats", help="Show funnel, tier distribution, and top active S/A leads")
    sub.add_parser("board", help="Rebuild dashboard/index.html & dashboard/v2.json")

    ck = sub.add_parser("check", help="Instant company dedup + blocklist check")
    ck.add_argument("company")

    sc = sub.add_parser("score", help="Score a job against persona/character.json (0-100, S/A/B/C/D)")
    sc.add_argument("--company", required=True)
    sc.add_argument("--role", required=True)
    sc.add_argument("--jd", default="")
    sc.add_argument("--city", default="")
    sc.add_argument("--pay", default="")
    sc.add_argument("--employer", default="")

    ad = sub.add_parser("add", help="Add or update a lead/application with auto Character Score")
    ad.add_argument("--id", default="")
    ad.add_argument("--company", required=True)
    ad.add_argument("--role", required=True)
    ad.add_argument("--platform", default="direct")
    ad.add_argument("--city", default="")
    ad.add_argument("--pay", default="")
    ad.add_argument("--track", default="general")
    ad.add_argument("--source", default="inbound")
    ad.add_argument("--employer", default="direct")
    ad.add_argument("--status", default="submitted")
    ad.add_argument("--url", default="")
    ad.add_argument("--evidence", default="")
    ad.add_argument("--next", default="")
    ad.add_argument("--notes", default="")

    st = sub.add_parser("stage", help="Update stage/next action for an application")
    st.add_argument("id")
    st.add_argument("--status", required=True)
    st.add_argument("--replied", default="")
    st.add_argument("--interview", default="")
    st.add_argument("--next", default="")
    st.add_argument("--notes", default="")

    iv = sub.add_parser("interview", help="Manage interviews")
    iv_sub = iv.add_subparsers(dest="iv_cmd", required=True)
    iv_sub.add_parser("list")
    iv_add = iv_sub.add_parser("add")
    iv_add.add_argument("--app-id", default="")
    iv_add.add_argument("--company", required=True)
    iv_add.add_argument("--role", required=True)
    iv_add.add_argument("--round", required=True)
    iv_add.add_argument("--interviewer", default="")
    iv_add.add_argument("--at", required=True, help="YYYY-MM-DD HH:MM")
    iv_add.add_argument("--prep", default="")
    iv_add.add_argument("--recording", default="")

    lk = sub.add_parser("lock", help="Manage platform mutex locks (state/lock.json)")
    lk_sub = lk.add_subparsers(dest="lk_cmd", required=True)
    lk_sub.add_parser("status")
    lk_acq = lk_sub.add_parser("acquire")
    lk_acq.add_argument("platform")
    lk_acq.add_argument("--owner", default="agent")
    lk_acq.add_argument("--note", default="")
    lk_rel = lk_sub.add_parser("release")
    lk_rel.add_argument("platform")

    mt = sub.add_parser("meetings", help="List latest MeetingRecorder Pro recordings")
    mt.add_argument("--limit", type=int, default=5)

    ml = sub.add_parser("mail", help="Sweep configured Apple Mail account + Gmail CLI and classify alerts")
    ml.add_argument("--days", type=int, default=2)
    ml.add_argument("--limit", type=int, default=12)

    ib = sub.add_parser("inbox", help="Web-First read-only inbox sweep (maimai/liepin/boss/linkedin)")
    ib.add_argument("--platforms", default="maimai,liepin,boss,linkedin")

    wr = sub.add_parser("web-read", help="Read full chat/JD card of a contact on maimai or liepin")
    wr.add_argument("platform", choices=["maimai", "liepin"])
    wr.add_argument("contact")
    wr.add_argument("--slug", default="")

    wp = sub.add_parser("web-reply", help="Accept resume (optional) and send verified reply on maimai or liepin")
    wp.add_argument("platform", choices=["maimai", "liepin"])
    wp.add_argument("contact")
    wp.add_argument("--msg", required=True)
    wp.add_argument("--accept", action="store_true", help="Click resume-request accept first (never shares private IM)")
    wp.add_argument("--slug", default="")
    wp.add_argument("--dedupe", default="")
    wp.add_argument("--force", action="store_true")

    lr = sub.add_parser("log-reply", help="Atomically record a verified reply to SQLite + reply-log.md + dashboard")
    lr.add_argument("--id", default="")
    lr.add_argument("--company", required=True)
    lr.add_argument("--role", required=True)
    lr.add_argument("--platform", default="maimai")
    lr.add_argument("--city", default="")
    lr.add_argument("--pay", default="")
    lr.add_argument("--employer", default="direct")
    lr.add_argument("--msg", required=True)
    lr.add_argument("--evidence", required=True)
    lr.add_argument("--next", default="Awaiting recruiter response")
    lr.add_argument("--notes", default="")

    pl = sub.add_parser("pulse", help="Update state/automation.json heartbeat and refresh dashboard")
    pl.add_argument("--status", default="RUNNING")
    pl.add_argument("--note", required=True)

    args = p.parse_args(argv)

    if args.cmd == "init":
        dst = ROOT / "persona"
        if dst.exists():
            _out({"ok": True, "created": False, "path": str(dst), "note": "persona/ already exists"})
            return 0
        shutil.copytree(PERSONA_EXAMPLE_DIR, dst)
        _out({"ok": True, "created": True, "path": str(dst), "note": "Edit persona/character.json and persona/blocklist.json"})
        return 0

    conn = connect()

    if args.cmd == "demo":
        res = seed_demo_data(conn)
        out = generate_board(conn)
        res["dashboard"] = str(out)
        _out(res)
        return 0

    if args.cmd == "stats":
        total = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        tiers = dict(conn.execute("SELECT tier, COUNT(*) FROM applications GROUP BY tier").fetchall())
        statuses = dict(conn.execute("SELECT status, COUNT(*) FROM applications GROUP BY status").fetchall())
        top = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, company, role, city, pay, tier, character_score, status, applied_at, next_action
                FROM applications
                WHERE status IN ('interviewing','screening','replied','scouted')
                   OR tier='S'
                ORDER BY character_score DESC, applied_at DESC LIMIT 10
                """
            ).fetchall()
        ]
        _out({"total": total, "tiers": tiers, "statuses": statuses, "top_active": top})
        return 0

    if args.cmd == "board":
        out = generate_board(conn)
        _out({"ok": True, "dashboard": str(out)})
        return 0

    if args.cmd == "check":
        _out(check_company(conn, args.company))
        return 0

    if args.cmd == "score":
        _out(score_job(args.company, args.role, args.jd, args.city, args.pay, args.employer))
        return 0

    if args.cmd == "add":
        aid = args.id or f"jp-{today_local().replace('-','')}-{args.platform}-{slugify(args.company)}"
        row = upsert_application(
            conn,
            {
                "id": aid,
                "company": args.company,
                "role": args.role,
                "platform": args.platform,
                "city": args.city,
                "pay": args.pay,
                "track": args.track,
                "source": args.source,
                "employer": args.employer,
                "status": args.status,
                "job_url": args.url,
                "evidence": args.evidence,
                "next_action": args.next,
                "notes": args.notes,
            },
        )
        log_event(conn, "add", f"{args.company} · {args.role} [{row['tier']} {row['character_score']}]", aid)
        conn.commit()
        generate_board(conn)
        _out(row)
        return 0

    if args.cmd == "stage":
        cur = conn.execute("SELECT * FROM applications WHERE id = ?", (args.id,)).fetchone()
        if not cur:
            print(f"Not found: {args.id}", file=sys.stderr)
            return 1
        d = dict(cur)
        d["status"] = args.status
        if args.replied:
            d["replied_at"] = args.replied
        if args.interview:
            d["interview_at"] = args.interview
        if args.next:
            d["next_action"] = args.next
        if args.notes:
            d["notes"] = args.notes
        row = upsert_application(conn, d)
        log_event(conn, "stage", f"{d['company']} -> {args.status}", args.id)
        conn.commit()
        generate_board(conn)
        _out(row)
        return 0

    if args.cmd == "interview":
        if args.iv_cmd == "list":
            rows = [dict(r) for r in conn.execute("SELECT * FROM interviews ORDER BY scheduled_at DESC").fetchall()]
            _out(rows)
            return 0
        if args.iv_cmd == "add":
            conn.execute(
                """
                INSERT INTO interviews(app_id, company, role, round, interviewer, scheduled_at, status, prep_path, recording_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'scheduled', ?, ?, ?)
                """,
                (args.app_id, args.company, args.role, args.round, args.interviewer, args.at, args.prep, args.recording, now_local()),
            )
            log_event(conn, "interview", f"Scheduled {args.company} {args.round} @ {args.at}", args.app_id)
            conn.commit()
            generate_board(conn)
            _out({"ok": True, "company": args.company, "round": args.round, "at": args.at})
            return 0

    if args.cmd == "lock":
        if args.lk_cmd == "status":
            _out(read_lock())
        elif args.lk_cmd == "acquire":
            _out(set_lock(args.platform, args.owner, args.note, release=False))
        elif args.lk_cmd == "release":
            _out(set_lock(args.platform, "", "", release=True))
        return 0

    if args.cmd == "meetings":
        _out(meeting.list_recordings(limit=args.limit))
        return 0

    if args.cmd == "mail":
        _out(mail.sweep_mail(days=args.days, limit=args.limit))
        return 0

    if args.cmd == "inbox":
        plats = [x.strip() for x in args.platforms.split(",") if x.strip()]
        _out(web.run_inbox(plats))
        return 0

    if args.cmd == "web-read":
        _out(web.web_read(args.platform, args.contact, slug=args.slug))
        return 0

    if args.cmd == "web-reply":
        _out(
            web.web_reply(
                args.platform,
                args.contact,
                msg=args.msg,
                accept=args.accept,
                slug=args.slug,
                dedupe_token=args.dedupe,
                force=args.force,
            )
        )
        return 0

    if args.cmd == "log-reply":
        aid = args.id or f"{args.platform}-{today_local().replace('-','')}-{slugify(args.company)}"
        row = upsert_application(
            conn,
            {
                "id": aid,
                "company": args.company,
                "role": args.role,
                "platform": args.platform,
                "city": args.city,
                "pay": args.pay,
                "source": "inbound",
                "employer": args.employer,
                "status": "replied",
                "replied_at": today_local(),
                "evidence": args.evidence,
                "next_action": args.next,
                "notes": args.notes or args.msg[:180],
            },
        )
        log_event(conn, "reply", f"{args.company} · {args.role} [{row['tier']} {row['character_score']}]", aid)
        conn.commit()
        reply_log = ROOT / "state/reply-log.md"
        reply_log.parent.mkdir(parents=True, exist_ok=True)
        entry = (
            f"\n### {now_local()} · {args.platform} · {args.company} ({args.role} · {args.city} · {args.pay} · {row['tier']}/{row['character_score']})\n"
            f"- **Sent**: `{args.msg}`\n"
            f"- **Evidence**: `{args.evidence}`\n"
            f"- **Next**: {args.next}\n"
        )
        with reply_log.open("a", encoding="utf-8") as fh:
            fh.write(entry)
        generate_board(conn)
        _out(row)
        return 0

    if args.cmd == "pulse":
        auto_path = ROOT / "state/automation.json"
        auto_path.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(auto_path.read_text(encoding="utf-8")) if auto_path.exists() else {}
        data["last_pulse_at"] = now_local()
        data["status"] = args.status
        hi = data.get("highlights") if isinstance(data.get("highlights"), list) else []
        data["highlights"] = [f"[{now_local()}] {args.note}"] + [x for x in hi if x][:5]
        auto_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        generate_board(conn)
        _out(data)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
