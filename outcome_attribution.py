from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(".")
LEADS_FILE = BASE_DIR / "leads_ready.csv"
MATCHES_FILE = BASE_DIR / "matches_ready.csv"
CANDIDATES_FILE = BASE_DIR / "candidates_review.csv"
PIPELINE_FILE = BASE_DIR / "velrix_pipeline.csv"
TELEMETRY_FILE = BASE_DIR / "telemetry_bus.json"
OUTCOME_FILE = BASE_DIR / "outcome_attribution.json"
LEARNING_FILE = BASE_DIR / "outcome_learnings.json"
MOMENTUM_FILE = BASE_DIR / "revenue_momentum.json"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _safe_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _percent(numerator: int | float, denominator: int | float) -> float:
    if not denominator:
        return 0.0
    return round((float(numerator) / float(denominator)) * 100.0, 2)


def _value(row: dict[str, str], *keys: str) -> str:
    for key in keys:
        v = _clean(row.get(key, ""))
        if v:
            return v
    return ""


def _load_rows() -> dict[str, list[dict[str, str]]]:
    return {
        "leads": _safe_read_csv(LEADS_FILE),
        "matches": _safe_read_csv(MATCHES_FILE),
        "candidates": _safe_read_csv(CANDIDATES_FILE),
        "pipeline": _safe_read_csv(PIPELINE_FILE),
    }


def _classify_signal(row: dict[str, str]) -> str:
    status = _value(row, "reply_status", "send_status", "status").upper()
    signal = _value(row, "signal_type", "signal_title", "match_type").upper()
    if "HOT" in status or "RFQ" in status:
        return "hot_rfq"
    if "REPLIED" in status:
        return "replied"
    if "OPT_OUT" in status or "STOP" in status:
        return "opt_out"
    if "BOUNCE" in status:
        return "bounced"
    if "NEEDS_MANUAL_LOOKUP" in status:
        return "manual_lookup"
    if "EXPANSION" in signal:
        return "expansion"
    if "JOB" in signal:
        return "job_posting"
    return signal.lower() or "unknown"


def _stages_for_row(row: dict[str, str]) -> list[str]:
    stages = []
    send_status = _value(row, "send_status").upper()
    reply_status = _value(row, "reply_status").upper()
    follow_up = _value(row, "follow_up_stage")
    status = _value(row, "status").upper()
    if send_status:
        stages.append(send_status)
    if reply_status:
        stages.append(reply_status)
    if follow_up:
        stages.append(f"FOLLOWUP_{follow_up}")
    if status:
        stages.append(status)
    return stages or ["UNKNOWN"]


def _identity(row: dict[str, str]) -> str:
    return _value(
        row,
        "email_found",
        "email",
        "candidate_email",
        "buyer_email",
        "domain",
        "website",
        "company",
        "company_guess",
        "buyer_company",
    ).lower()


def _infer_persona(row: dict[str, str]) -> str:
    text = " ".join(
        [
            _value(row, "signal_type"),
            _value(row, "signal_detail"),
            _value(row, "title"),
            _value(row, "buyer_role"),
            _value(row, "contact_name"),
        ]
    ).lower()
    if any(token in text for token in ["procurement", "sourcing", "buyer", "purchase"]):
        return "procurement"
    if any(token in text for token in ["supply chain", "logistics"]):
        return "operations"
    if any(token in text for token in ["ceo", "founder", "owner"]):
        return "founder"
    if any(token in text for token in ["engineering", "maintenance", "plant", "factory", "production"]):
        return "operations_lead"
    if any(token in text for token in ["finance", "accounting"]):
        return "finance"
    return "unknown"


def build_outcome_attribution() -> dict[str, Any]:
    rows = _load_rows()
    leads = rows["leads"]
    matches = rows["matches"]
    candidates = rows["candidates"]
    pipeline = rows["pipeline"]
    telemetry = _safe_read_json(TELEMETRY_FILE, {})

    funnel = {
        "lead_rows": len(leads),
        "matches_rows": len(matches),
        "candidate_rows": len(candidates),
        "pipeline_rows": len(pipeline),
        "sent": sum(1 for r in matches if _value(r, "send_status").upper() == "SENT"),
        "hot_rfq": sum(1 for r in matches if _value(r, "reply_status").upper() == "RFQ_HOT"),
        "replied": sum(1 for r in matches if _value(r, "reply_status").upper() == "REPLIED"),
        "opt_out": sum(1 for r in matches if _value(r, "reply_status").upper() == "OPT_OUT"),
        "bounced": sum(1 for r in matches if _value(r, "reply_status").upper() == "BOUNCED"),
    }

    by_signal: Counter[str] = Counter()
    by_persona: Counter[str] = Counter()
    by_country: Counter[str] = Counter()
    by_stage: Counter[str] = Counter()
    by_domain: Counter[str] = Counter()
    by_company: Counter[str] = Counter()
    result_map: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "total": 0,
        "sent": 0,
        "hot_rfq": 0,
        "replied": 0,
        "opt_out": 0,
        "bounced": 0,
        "manual_lookup": 0,
    })

    for row in leads:
        signal = _classify_signal(row)
        persona = _infer_persona(row)
        country = _value(row, "country", "buyer_country") or "unknown"
        company = _value(row, "company", "company_guess", "buyer_company") or "unknown"
        domain = _value(row, "domain", "website", "source_domain") or "unknown"
        stage = _value(row, "status").upper() or "UNKNOWN"
        identity = _identity(row)

        by_signal[signal] += 1
        by_persona[persona] += 1
        by_country[country] += 1
        by_stage[stage] += 1
        by_domain[domain] += 1
        by_company[company] += 1

        bucket = result_map[signal]
        bucket["total"] += 1
        if stage == "NEEDS_MANUAL_LOOKUP":
            bucket["manual_lookup"] += 1
        if stage == "HOT" or stage == "RFQ_HOT":
            bucket["hot_rfq"] += 1
        if stage == "OPT_OUT":
            bucket["opt_out"] += 1

        if identity:
            bucket["sent"] += 1 if any(_value(m, "buyer_email", "email_found", "email").lower() == identity for m in matches) else 0
            bucket["replied"] += 1 if any(_value(m, "buyer_email", "email_found", "email").lower() == identity and _value(m, "reply_status").upper() == "REPLIED" for m in matches) else 0

    for row in matches:
        signal = _classify_signal(row)
        persona = _infer_persona(row)
        country = _value(row, "country", "buyer_country") or "unknown"
        domain = _value(row, "domain", "website", "source_domain") or "unknown"
        company = _value(row, "buyer_company", "company") or "unknown"
        stage = _value(row, "reply_status").upper() or "UNKNOWN"
        send_status = _value(row, "send_status").upper() or "UNKNOWN"
        follow_stage = _value(row, "follow_up_stage") or "0"
        identity = _identity(row)

        by_signal[signal] += 1
        by_persona[persona] += 1
        by_country[country] += 1
        by_stage[f"REPLY_{stage}"] += 1
        by_domain[domain] += 1
        by_company[company] += 1

        bucket = result_map[signal]
        bucket["total"] += 1
        bucket["sent"] += 1 if send_status == "SENT" else 0
        bucket["hot_rfq"] += 1 if stage == "RFQ_HOT" else 0
        bucket["replied"] += 1 if stage == "REPLIED" else 0
        bucket["opt_out"] += 1 if stage == "OPT_OUT" else 0
        bucket["bounced"] += 1 if stage == "BOUNCED" else 0
        bucket["manual_lookup"] += 1 if follow_stage in {"1", "2"} and stage == "UNKNOWN" else 0

    attributed = []
    for signal, stats in result_map.items():
        attributed.append(
            {
                "signal": signal,
                "rows": stats["total"],
                "sent_rate": _percent(stats["sent"], stats["total"]),
                "reply_rate": _percent(stats["replied"], stats["total"]),
                "hot_rfq_rate": _percent(stats["hot_rfq"], stats["total"]),
                "opt_out_rate": _percent(stats["opt_out"], stats["total"]),
                "bounce_rate": _percent(stats["bounced"], stats["total"]),
                "manual_lookup_rate": _percent(stats["manual_lookup"], stats["total"]),
            }
        )
    attributed.sort(key=lambda item: (item["hot_rfq_rate"], item["reply_rate"], item["sent_rate"]), reverse=True)

    best_performers = {
        "signals": attributed[:8],
        "personas": [{"persona": k, "count": v} for k, v in by_persona.most_common(8)],
        "countries": [{"country": k, "count": v} for k, v in by_country.most_common(8)],
        "domains": [{"domain": k, "count": v} for k, v in by_domain.most_common(8)],
        "companies": [{"company": k, "count": v} for k, v in by_company.most_common(8)],
    }

    recommendations = []
    if attributed:
        top = attributed[0]
        recommendations.append(f"Double down on {top['signal']} because it has the strongest hot RFQ / reply signal.")
    if funnel["opt_out"] > 0:
        recommendations.append("Tighten suppression and wording on sequences that trigger opt-outs.")
    if funnel["bounced"] > 0:
        recommendations.append("Prioritize domain hygiene and role-discovery before sending more waves.")
    if funnel["hot_rfq"] > 0:
        recommendations.append("Build a faster follow-up lane for RFQ-hot replies.")
    if not recommendations:
        recommendations.append("Continue gathering signal; current volume is too small for strong attribution.")

    learning = {
        "generated_at": _now_iso(),
        "funnel": funnel,
        "best_performers": best_performers,
        "recommendations": recommendations,
        "telemetry_summary": telemetry.get("summary", {}),
        "top_sources": telemetry.get("source_counts", {}),
        "top_stage_counts": telemetry.get("stage_counts", {}),
    }

    momentum = {
        "generated_at": _now_iso(),
        "weighted_health_score": round(
            funnel["hot_rfq"] * 5 + funnel["replied"] * 3 - funnel["opt_out"] * 2 - funnel["bounced"] * 2,
            2,
        ),
        "signal_leadership": attributed[:5],
        "top_recommendations": recommendations[:5],
    }

    attribution = {
        "generated_at": _now_iso(),
        "funnel": funnel,
        "by_signal": attributed,
        "by_persona": best_performers["personas"],
        "by_country": best_performers["countries"],
        "by_domain": best_performers["domains"],
        "by_company": best_performers["companies"],
        "recommendations": recommendations,
    }

    _safe_write_json(OUTCOME_FILE, attribution)
    _safe_write_json(LEARNING_FILE, learning)
    _safe_write_json(MOMENTUM_FILE, momentum)

    print(
        f"[Outcome Attribution] sent={funnel['sent']} | hot_rfq={funnel['hot_rfq']} | replied={funnel['replied']} | opt_out={funnel['opt_out']} | bounced={funnel['bounced']}"
    )
    return attribution


if __name__ == "__main__":
    build_outcome_attribution()
