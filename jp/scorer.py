"""Deterministic Character-First Job Scorer (0-100 + S/A/B/C/D tier).

Driven entirely by persona/character.json and persona/blocklist.json (falls back to persona.example/).
Zero LLM drift, millisecond execution, 100% reproducible.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import resolve_persona_dir

_CACHE: dict[str, Any] = {}


def load_persona(persona_dir: Path | None = None, force_reload: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    target = persona_dir or resolve_persona_dir()
    key = str(target)
    if force_reload or key not in _CACHE:
        char_path = target / "character.json"
        block_path = target / "blocklist.json"
        char_data = json.loads(char_path.read_text(encoding="utf-8"))
        block_data = json.loads(block_path.read_text(encoding="utf-8")) if block_path.exists() else {}
        _CACHE[key] = (char_data, block_data)
    return _CACHE[key]


def parse_pay_upper_k(pay: str) -> float | None:
    """Extract monthly or annual salary upper bound in K (handles 25-45K, 2-4万, $140k-$180k)."""
    if not pay:
        return None
    s = pay.lower().replace("～", "-").replace("~", "-").replace(",", "")
    # Match "2-4万" or "2.5-5w"
    m = re.search(r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*[万w]", s)
    if m:
        return float(m.group(2)) * 10.0
    # Match "25k-45k", "25-45k", "$140k-$180k"
    m = re.search(r"\$?(\d+(?:\.\d+)?)\s*k?\s*-\s*\$?(\d+(?:\.\d+)?)\s*k", s)
    if m:
        return float(m.group(2))
    # Single number like "30k" or "3万"
    m = re.search(r"(\d+(?:\.\d+)?)\s*[万w]", s)
    if m:
        return float(m.group(1)) * 10.0
    m = re.search(r"\$?(\d+(?:\.\d+)?)\s*k", s)
    if m:
        return float(m.group(1))
    return None


def check_blocklist(company: str, text: str = "", persona_dir: Path | None = None) -> list[str]:
    _, block = load_persona(persona_dir)
    hay = f"{company} {text}".lower()
    hits: list[str] = []
    for entry in block.get("never_companies", []):
        for kw in entry.get("keywords", []):
            if kw.lower() in hay:
                hits.append(f"blocklist({entry['name']}: {kw})")
                break
    for cond in block.get("never_conditions", []):
        if cond.lower() in hay:
            hits.append(f"hard_redline({cond})")
    return hits


def score_job(
    company: str,
    role: str,
    jd: str = "",
    city: str = "",
    pay: str = "",
    employer: str = "",
    persona_dir: Path | None = None,
) -> dict[str, Any]:
    """Score a job against the active persona configuration (0-100, S/A/B/C/D)."""
    char, _ = load_persona(persona_dir)
    title_l = (role or "").lower()
    full_l = f"{company} {role} {jd} {city} {pay}".lower()
    reasons: list[str] = []
    warnings: list[str] = []

    # 1. Hard blocklist check
    block_hits = check_blocklist(company, f"{role} {jd}", persona_dir=persona_dir)
    if block_hits:
        return {
            "score": 10,
            "tier": "D",
            "verdict": "SKIP",
            "reasons": [],
            "warnings": block_hits,
        }

    # 2. Hard tech/role mismatches
    hard_hits = [kw for kw in char.get("hard_reject_title_or_jd", []) if kw.lower() in full_l]
    if "android" in title_l and not any(k in title_l for k in ("ios", "mobile", "client", "客户端", "移动端")):
        hard_hits.append("android-only-title")
    if hard_hits:
        return {
            "score": 20,
            "tier": "D",
            "verdict": "SKIP",
            "reasons": [],
            "warnings": [f"hard_mismatch: {', '.join(sorted(set(hard_hits))[:5])}"],
        }

    score = 45  # Neutral baseline

    # 3. Home-field stack & product match (S / A / B signals)
    s_hits = [kw for kw in char.get("s_tier_signals", []) if kw.lower() in full_l]
    a_hits = [kw for kw in char.get("a_tier_signals", []) if kw.lower() in full_l]
    b_hits = [kw for kw in char.get("b_tier_signals", []) if kw.lower() in full_l]

    if s_hits:
        pts = min(30, 12 + len(s_hits) * 5)
        score += pts
        reasons.append(f"S-tier signals (+{pts}): {', '.join(s_hits[:5])}")
    if a_hits:
        pts = min(20, 8 + len(a_hits) * 4)
        score += pts
        reasons.append(f"A-tier signals (+{pts}): {', '.join(a_hits[:5])}")
    if b_hits:
        pts = min(10, len(b_hits) * 3)
        score += pts
        reasons.append(f"B-tier signals (+{pts}): {', '.join(b_hits[:4])}")

    # 4. Trap / safe-harbor / early-startup risk adjustments
    trap_hits = [kw for kw in char.get("trap_signals", []) if kw.lower() in full_l]
    if trap_hits:
        pen = min(24, len(trap_hits) * 10)
        score -= pen
        warnings.append(f"trap_signals (-{pen}): {', '.join(trap_hits[:4])}")

    safe_hits = [kw for kw in char.get("safe_harbor_signals", []) if kw.lower() in full_l]
    if safe_hits:
        pts = min(16, 6 + len(safe_hits) * 3)
        score += pts
        reasons.append(f"safe_harbor (+{pts}): {', '.join(safe_hits[:4])}")

    caution_hits = [kw for kw in char.get("startup_caution_signals", []) if kw.lower() in full_l]
    exempt_kws = [k.lower() for k in char.get("startup_caution_exemptions", ["remote", "hybrid", "public", "listed", "mnc", "外企", "已上市"])]
    if caution_hits and not any(k in full_l for k in exempt_kws):
        pen = min(20, 10 + len(caution_hits) * 5)
        score -= pen
        warnings.append(f"early_startup_risk (-{pen}): {', '.join(caution_hits[:3])}")

    # 5. Location & Remote match (fully config-driven)
    city_hay = f"{city} {role} {jd}".lower()
    top_cities = [c.lower() for c in char.get("top_priority_cities", ["remote", "work from home", "wfh"])]
    pref_cities = [c.lower() for c in char.get("preferred_cities", [])]
    cond_cities = [c.lower() for c in char.get("conditional_cities", [])]
    avoid_cities = [c.lower() for c in char.get("avoid_cities", [])]

    if any(c in city_hay for c in top_cities):
        score += 12
        reasons.append(f"top_priority_location (+12): {city or 'top/remote'}")
    elif any(c in city_hay for c in avoid_cities) and not any(c in city_hay for c in pref_cities):
        score -= 30
        warnings.append(f"avoid_city (-30): {city or 'see JD'}")
    elif any(c in city_hay for c in pref_cities):
        score += 10
        reasons.append(f"preferred_city (+10): {city}")
    elif any(c in city_hay for c in cond_cities):
        score += 4
        reasons.append(f"conditional_city (+4): {city}")

    # 6. Compensation match
    upper_k = parse_pay_upper_k(pay)
    floor_k = char.get("salary_floor_k", 18)
    comfy_k = char.get("salary_comfortable_k", 24)
    high_k = char.get("salary_high_k", 35)
    if upper_k is not None:
        if upper_k < floor_k:
            score -= 25
            warnings.append(f"below_salary_floor_{floor_k}k (-25): {pay}")
        elif upper_k >= high_k:
            score += 12
            reasons.append(f"high_comp (+12): {pay}")
        elif upper_k >= comfy_k:
            score += 7
            reasons.append(f"target_comp (+7): {pay}")

    # 7. Direct employer bonus
    if employer == "direct":
        score += 5
        reasons.append("direct_hire (+5)")

    score = max(0, min(100, int(round(score))))
    if score >= 85:
        tier, verdict = "S", "PRIORITY"
    elif score >= 72:
        tier, verdict = "A", "PURSUE"
    elif score >= 58:
        tier, verdict = "B", "CONSIDER"
    elif score >= 45:
        tier, verdict = "C", "LOW"
    else:
        tier, verdict = "D", "SKIP"

    return {
        "score": score,
        "tier": tier,
        "verdict": verdict,
        "reasons": reasons,
        "warnings": warnings,
    }
