"""Unit tests for Job Partner Kit core engine (scorer, SQLite SSOT, locks, mail classifier, static board)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from jp.board import generate_board
from jp.db import check_company, connect, read_lock, seed_demo_data, set_lock, upsert_application
from jp.drivers.mail import _classify
from jp.scorer import parse_pay_upper_k, score_job


class TestJobPartnerKit(unittest.TestCase):
    def test_parse_pay_upper_k(self):
        self.assertEqual(parse_pay_upper_k("25k-45k"), 45.0)
        self.assertEqual(parse_pay_upper_k("2-4万"), 40.0)
        self.assertEqual(parse_pay_upper_k("$140k-$180k"), 180.0)
        self.assertIsNone(parse_pay_upper_k("Negotiable"))

    def test_character_scorer_tiers(self):
        # S-tier home field
        s = score_job(
            company="Acme Creative Labs",
            role="Senior macOS & AI Product Engineer",
            city="Remote",
            pay="30k-45k",
            employer="direct",
            jd="Swift SwiftUI macOS AI coding developer tools productivity hybrid WLB",
        )
        self.assertEqual(s["tier"], "S")
        self.assertGreaterEqual(s["score"], 85)

        # A-tier strong fit
        a = score_job(
            company="Northstar Cloud",
            role="Solutions Engineer (SDK & API Integration)",
            city="Singapore",
            pay="26k-36k",
            employer="direct",
            jd="Customer-facing SDK and TypeScript integration engineering at a public company.",
        )
        self.assertIn(a["tier"], ("S", "A"))
        self.assertGreaterEqual(a["score"], 72)

        # D-tier hard mismatch
        d_stack = score_job(
            company="Legacy Corp",
            role="Java Backend Engineer",
            city="Remote",
            pay="30k-40k",
            jd="Spring Boot Java Backend microservices",
        )
        self.assertEqual(d_stack["tier"], "D")

        # D-tier blocklist / redline
        d_block = score_job(
            company="Example Body-Shop Agency",
            role="iOS Developer",
            city="Remote",
            pay="25k-35k",
        )
        self.assertEqual(d_block["tier"], "D")

        d_996 = score_job(
            company="Hustle Inc",
            role="Full-Stack Engineer",
            city="Remote",
            pay="25k-35k",
            jd="996 culture fast paced",
        )
        self.assertEqual(d_996["tier"], "D")

    def test_sqlite_roundtrip_dedup_locks_and_board(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            conn = connect(root / "jp.db")
            res = seed_demo_data(conn)
            self.assertEqual(res["seeded"], 3)

            row = upsert_application(
                conn,
                {
                    "id": "test-custom-1",
                    "company": "Studio Nova",
                    "role": "macOS SwiftUI Engineer",
                    "city": "Remote",
                    "pay": "35k-45k",
                    "employer": "direct",
                    "notes": "Swift SwiftUI macOS audio tools WLB",
                },
            )
            conn.commit()
            self.assertEqual(row["tier"], "S")

            chk = check_company(conn, "Studio Nova")
            self.assertEqual(chk["count"], 1)
            self.assertFalse(chk["blocked"])

            # Mutex lock acquire & release
            lock_file = root / "lock.json"
            set_lock("linkedin", "agent", "inbox sweep", release=False, lock_path=lock_file)
            self.assertIn("linkedin", read_lock(lock_file)["active"])
            set_lock("linkedin", "", "", release=True, lock_path=lock_file)
            self.assertNotIn("linkedin", read_lock(lock_file)["active"])

            # Static HTML board projection
            board_html = generate_board(conn, out_dir=root / "dashboard")
            self.assertTrue(board_html.exists())
            self.assertIn("Studio Nova", board_html.read_text(encoding="utf-8"))
            conn.close()

    def test_mail_classifier(self):
        self.assertEqual(_classify("ATS <no-reply@greenhouse.io>", "Interview Invitation"), "interview_or_ats")
        self.assertEqual(_classify("Talent Team <hr@example.com>", "Application update: unfortunately"), "template_rejection")
        self.assertEqual(_classify("Recruiter", "HRBP reaching out about a role"), "recruiter_invite")
        self.assertEqual(_classify("Security <no-reply@example.com>", "Security alert on your account"), "personal_alert")
        self.assertEqual(_classify("Newsletter", "Weekly Tech Digest"), "noise")


if __name__ == "__main__":
    unittest.main()
