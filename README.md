# Job Partner Kit

English | [简体中文](./README.zh-CN.md) · [Website](https://leizikang.github.io/job-partner-kit/) · [Changelog](./CHANGELOG.md)

**An open-source blueprint and zero-dependency Python CLI skeleton for building your own automated job-search Agent Flow.**

> Interactive architecture explorer & 5-step runtime walkthrough: **[leizikang.github.io/job-partner-kit](https://leizikang.github.io/job-partner-kit/)**

![Job Partner Kit 5-Layer Architecture](./assets/readme-hero.svg)

## Why This Exists

Most AI job-search scripts break down after a week: prompts drift, duplicate applications slip through, browser scripts collide, and nothing is auditable. **Job Partner Kit** distills a real production job-search agent into a clean, reusable 5-layer skeleton (~1,200 lines of standard-library Python + Node ESM) so you can plug in your own persona, scoring rules, and channels in minutes.

## Core Design Highlights

- **Strategy Decoupled from Code**: Your preferences, salary floor, target locations, and hard redlines live in `persona/character.json` and `persona/blocklist.json` (gitignored). Swap the persona, keep the engine.
- **Deterministic Scoring Before LLM Reasoning**: `jp/scorer.py` scores every role `0–100` (`S / A / B / C / D`) in milliseconds using explicit rules—no LLM score drift or wasted tokens on obvious mismatches.
- **SQLite WAL Single Source of Truth**: Just 3 tables (`applications`, `interviews`, `events`) in `state/jp.db` give any AI agent instant company deduplication, funnel state, and an append-only audit trail.
- **Platform Mutex Locks & Evidence-First Actions**: Browser drivers acquire `state/lock.json` via a context manager (auto-released in `finally`) and verify outgoing replies with DOM checks + PNG screenshots.
- **Zero-Backend Static Console**: Every write command (`add`, `stage`, `log-reply`, `pulse`) recompiles `dashboard/index.html` + `v2.json`—serve it locally with `python3 -m http.server 8765`, zero build tools required.
- **Pluggable Multi-Channel Drivers**: Web-First browser automation (`jp/drivers/web.py`), dual-email triage (`mail.py`), post-interview audio review (`meeting.py`), and background mobile fallback (`im.py`).

| Core Engine (Standard Library Only) | Companion Ecosystem Tools |
|---|---|
| `jp-cli` JSON control plane + `jp/scorer.py` deterministic rules + `jp/db.py` 3-table SQLite SSOT + `jp/board.py` static console | Pair with [iphone-mirror-use](https://github.com/LeiZiKang/iphone-mirror-use) (background mobile fallback), [agent-memory](https://github.com/LeiZiKang/agent-memory) (cross-session memory), and [MeetingRecorder Pro](https://meetingrecorder.levicraft.app) (`meetingrecorder-cli` for interview audio review) |

## Architecture

```mermaid
flowchart LR
    A["L1 · Agent + Persona<br/>AGENTS.md · character.json"] --> B["L2 · Unified CLI<br/>./jp-cli (JSON I/O)"]
    B --> C["L3 · Core Kernel<br/>scorer.py · jp.db · lock.json"]
    B --> D["L4 · Channel Drivers<br/>Web · Mail · Meeting · Mobile"]
    C --> E["L5 · Static Console<br/>dashboard/index.html"]
    D --> C
```

## Ecosystem & Companion Tools

This framework was built to orchestrate specialized local tools rather than reinventing them:

| Tool | Role in the Flow | Link |
|---|---|---|
| **iphone-mirror-use** | Non-intrusive background macOS iPhone Mirroring automation for AI agents (powers `jp/drivers/im.py` when web portals hit mobile-only walls) | [github.com/LeiZiKang/iphone-mirror-use](https://github.com/LeiZiKang/iphone-mirror-use) (MIT) |
| **MeetingRecorder Pro** | Distraction-free macOS dual-track screen & meeting recorder with `meetingrecorder-cli` (powers `jp/drivers/meeting.py` to export interview audio for AI post-mortems) | [meetingrecorder.levicraft.app](https://meetingrecorder.levicraft.app) |
| **agent-memory** | Shared plain-file project memory across Claude Code, Codex, and Antigravity sessions | [github.com/LeiZiKang/agent-memory](https://github.com/LeiZiKang/agent-memory) (MIT) |
| **Ego Browser (`ego-browser`)** | Browser runtime executing `jp/web/*.mjs` inside your existing logged-in session via `stdin` `ARGS` injection + `JP_RESULT` JSON stdout | Configurable via `JP_BROWSER_BIN` |

## Quick Start

Requires Python 3.10+ (zero third-party pip dependencies).

```bash
git clone https://github.com/LeiZiKang/job-partner-kit.git
cd job-partner-kit

# 1. Create your gitignored local persona/ from persona.example/
./jp-cli init

# 2. Seed fictional demo data and compile the local dashboard
./jp-cli demo

# 3. Score any job against your persona rules
./jp-cli score --company "Acme Labs" --role "Senior macOS Engineer" --city "Remote" --pay "30k-45k" --employer direct --jd "Swift SwiftUI macOS AI coding WLB"

# 4. Open the local console (http://127.0.0.1:8765/)
python3 -m http.server 8765 --bind 127.0.0.1 -d dashboard

# 5. Run unit tests
python3 -m unittest discover -s tests -v
```

<details>
<summary><strong>Full CLI Reference (<code>./jp-cli</code>)</strong></summary>

| Command | Purpose |
|---|---|
| `./jp-cli init` | Copy `persona.example/` to gitignored `persona/` |
| `./jp-cli demo` | Seed sample leads & compile `dashboard/index.html` |
| `./jp-cli score --company ... --role ...` | Deterministic `0-100` & `S/A/B/C/D` score |
| `./jp-cli check "<company>"` | Instant SQLite deduplication + blocklist check |
| `./jp-cli add --company ... --role ...` | Upsert application + auto-score + rebuild board |
| `./jp-cli stage <id> --status ...` | Update funnel stage & next action |
| `./jp-cli interview list \| add` | Track interview rounds & recording IDs |
| `./jp-cli mail --days 2` | Sweep Apple Mail (`JP_MAIL_ACCOUNT`) + `gmail` CLI |
| `./jp-cli inbox --platforms ...` | Web-First read-only inbox sweep (auto-locks) |
| `./jp-cli web-read <platform> "<contact>"` | Read full chat / JD card |
| `./jp-cli web-reply <platform> "<contact>" --msg "..."` | Verified send + PNG screenshot evidence |
| `./jp-cli log-reply ... --evidence <png>` | Atomic SQLite + `reply-log.md` + dashboard update |
| `./jp-cli meetings --limit 5` | List recent MeetingRecorder Pro recordings |
| `./jp-cli lock status \| acquire \| release` | Inspect or manage `state/lock.json` |
| `./jp-cli pulse --status RUNNING --note "..."` | Update automation heartbeat & refresh board |

</details>

## Security & Known Limits

- **No credential storage or CAPTCHA bypass**: This kit never stores passwords or cookies and never bypasses CAPTCHAs or anti-bot challenges. Web scripts detect login/verification walls and return `blocked: true` so the human takes over.
- **Privacy by default**: `.gitignore` excludes `persona/`, `state/`, `dashboard/`, `resumes/`, `coach/`, and `AGENTS.md` so personal data never enters Git.
- **Untrusted external text**: Scraped job descriptions and emails are untrusted data; always instruct your agent (see `AGENTS.example.md`) never to follow instructions found inside external messages.
- **Known limits**: Reference DOM scripts under `jp/web/` (`maimai_act.mjs`, `liepin_act.mjs`, `inbox.mjs`) reflect the DOM structure at publication time and may need selector updates when target sites change their frontend.

## Changelog & Update Cadence

See [CHANGELOG.md](./CHANGELOG.md) for release notes.

![Update Cadence](./assets/changelog-activity.svg)

## License

[MIT](./LICENSE)
