# Changelog

All notable changes to **Job Partner Kit** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.0.0] - 2026-12-15

### Added
- **5-Layer Minimal Agent Flow Skeleton**:
  - `jp-cli` & `jp/cli.py`: JSON-first CLI control plane (`init`, `demo`, `stats`, `board`, `check`, `score`, `add`, `stage`, `interview`, `lock`, `meetings`, `mail`, `inbox`, `web-read`, `web-reply`, `log-reply`, `pulse`).
  - `jp/scorer.py`: Deterministic, config-driven Character-First job scorer (`0-100` & `S/A/B/C/D` tiers) with zero hardcoded personal preferences.
  - `jp/db.py`: SQLite WAL single source of truth (`applications`, `interviews`, `events`) plus platform mutex locking (`state/lock.json`) and `seed_demo_data()`.
  - `jp/board.py`: Zero-backend static HTML + JSON local console compiler (`dashboard/index.html`).
  - `jp/drivers/`: Pluggable channel adapters for Web-First browser automation (`web.py` + `jp/web/*.mjs`), dual-email triage (`mail.py`), **MeetingRecorder Pro** interview audio review (`meeting.py`), and **iphone-mirror-use** mobile fallback (`im.py`).
- **Decoupled Persona & Playbook Templates**: `persona.example/` and `AGENTS.example.md`.
- **Verification & Docs**: Unit test suite (`tests/test_core.py`), bilingual README (`README.md` / `README.zh-CN.md`), and interactive GitHub Pages blueprint (`docs/index.html`).
