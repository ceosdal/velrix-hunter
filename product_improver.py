from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(".")
LEADS_FILE = BASE_DIR / "leads_ready.csv"
MATCHES_FILE = BASE_DIR / "matches_ready.csv"
CANDIDATES_FILE = BASE_DIR / "candidates_review.csv"
PIPELINE_FILE = BASE_DIR / "velrix_pipeline.csv"
SUPPRESSION_FILE = BASE_DIR / "suppression_list.txt"
ALERTED_FILE = BASE_DIR / "alerted_hot_leads.json"
MEMORY_FILE = BASE_DIR / "product_memory.json"
TELEMETRY_FILE = BASE_DIR / "telemetry_snapshot.json"
FLAGS_FILE = BASE_DIR / "feature_flags.json"
EXPERIMENT_FILE = BASE_DIR / "experiment_registry.json"
BACKLOG_FILE = BASE_DIR / "product_backlog.json"
ACTION_FILE = BASE_DIR / "next_best_actions.json"
HEALTH_FILE = BASE_DIR / "health_report.json"
SUPPORT_FILE = BASE_DIR / "support_intelligence.json"
CLEANUP_FILE = BASE_DIR / "cleanup_actions.json"
DATA_DIRS = [BASE_DIR / "evidence_exports", BASE_DIR / "outbox_eml", BASE_DIR / "outbox_followup_eml"]

ROLE_PREFIXES = ["info", "contact", "sales", "engineering", "rfq", "procurement", "hello", "office"]


@dataclass
class FileState:
    path: str
    exists: bool
    row_count: int = 0
    updated_at: str | None = None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _clean(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _first_non_empty(row: dict[str, str], *keys: str) -> str:
    for key in keys:
        value = _clean(row.get(key, ""))
        if value:
            return value
    return ""


def _lower_set(values: list[str]) -> set[str]:
    return {str(v).strip().lower() for v in values if str(v).strip()}


def _file_state(path: Path) -> FileState:
    if not path.exists():
        return FileState(path=str(path), exists=False)
    try:
        stat = path.stat()
        return FileState(
            path=str(path),
            exists=True,
            row_count=len(_safe_read_csv(path)) if path.suffix.lower() == ".csv" else 0,
            updated_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
        )
    except Exception:
        return FileState(path=str(path), exists=True)


def _domain_from_url(raw: str) -> str:
    raw = _clean(raw)
    if not raw:
        return ""
    raw = re.sub(r"^https?://", "", raw, flags=re.I)
    raw = raw.split("/")[0]
    return raw.replace("www.", "").lower()


def _email_domain(email: str) -> str:
    email = _clean(email).lower()
    if "@" not in email:
        return ""
    return email.split("@", 1)[1].strip().lower()


def _extract_record_identity(row: dict[str, str]) -> tuple[str, str, str]:
    email = _first_non_empty(row, "email_found", "email", "candidate_email", "buyer_email")
    domain = _first_non_empty(row, "domain", "website", "source_domain")
    if not domain and email:
        domain = _email_domain(email)
    company = _first_non_empty(row, "buyer_company", "company", "company_guess", "company_name")
    return company, email, domain


def _load_suppression() -> set[str]:
    if not SUPPRESSION_FILE.exists():
        return set()
    try:
        return {line.strip().lower() for line in SUPPRESSION_FILE.read_text(encoding="utf-8").splitlines() if line.strip()}
    except Exception:
        return set()


def _load_rows() -> dict[str, list[dict[str, str]]]:
    return {
        "leads": _safe_read_csv(LEADS_FILE),
        "matches": _safe_read_csv(MATCHES_FILE),
        "candidates": _safe_read_csv(CANDIDATES_FILE),
        "pipeline": _safe_read_csv(PIPELINE_FILE),
    }


def _status_counts(rows: list[dict[str, str]], *status_keys: str) -> Counter:
    counter: Counter[str] = Counter()
    for row in rows:
        status = ""
        for key in status_keys:
            if _clean(row.get(key, "")):
                status = _clean(row.get(key, "")).upper()
                break
        if not status:
            status = "UNKNOWN"
        counter[status] += 1
    return counter


def _top_values(rows: list[dict[str, str]], key_candidates: tuple[str, ...], limit: int = 5) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    for row in rows:
        value = _first_non_empty(row, *key_candidates)
        if value:
            counts[value] += 1
    return [{"value": value, "count": count} for value, count in counts.most_common(limit)]


def _duplicate_stats(rows: list[dict[str, str]]) -> dict[str, Any]:
    seen_emails: Counter[str] = Counter()
    seen_domains: Counter[str] = Counter()
    for row in rows:
        _, email, domain = _extract_record_identity(row)
        if email:
            seen_emails[email.lower()] += 1
        if domain:
            seen_domains[domain.lower()] += 1
    dup_emails = sum(1 for _, c in seen_emails.items() if c > 1)
    dup_domains = sum(1 for _, c in seen_domains.items() if c > 1)
    return {
        "duplicate_emails": dup_emails,
        "duplicate_domains": dup_domains,
        "unique_emails": len(seen_emails),
        "unique_domains": len(seen_domains),
    }


def _build_support_intelligence(matches: list[dict[str, str]], leads: list[dict[str, str]]) -> dict[str, Any]:
    reply_status = _status_counts(matches, "reply_status")
    send_status = _status_counts(matches, "send_status")
    follow_stage = _status_counts(matches, "follow_up_stage")

    signal_types = Counter()
    pain_signals = Counter()
    for row in leads:
        signal_types[_clean(row.get("signal_type", "")).upper() or "UNKNOWN"] += 1
        text = " ".join(
            [
                _clean(row.get("signal_detail", "")),
                _clean(row.get("title", "")),
                _clean(row.get("company", "")),
            ]
        ).lower()
        for token in ["rfq", "quote", "expansion", "job posting", "pricing", "delay", "hot", "manual", "follow-up"]:
            if token in text:
                pain_signals[token.upper()] += 1

    return {
        "reply_status": dict(reply_status),
        "send_status": dict(send_status),
        "follow_up_stage": dict(follow_stage),
        "signal_types": signal_types.most_common(10),
        "recurring_pains": pain_signals.most_common(10),
    }


def _build_feature_flags(summary: dict[str, Any]) -> dict[str, Any]:
    flags = {
        "ENABLE_TELEMETRY_BUS": True,
        "ENABLE_PRODUCT_MEMORY": True,
        "ENABLE_EXPERIMENTS": summary["lead_totals"]["total_rows"] >= 1,
        "ENABLE_NEXT_BEST_ACTIONS": True,
        "ENABLE_SUPPORT_INTELLIGENCE": summary["support_intelligence"]["reply_status"],
        "ENABLE_DATA_HEALTH_GUARD": True,
        "ENABLE_DEDUPLICATION": summary["lead_totals"]["duplicate_emails"] > 0 or summary["lead_totals"]["duplicate_domains"] > 0,
        "ENABLE_HOT_LEAD_PRIORITY": summary["matches_totals"]["hot_rfq"] > 0,
        "ENABLE_MANUAL_LOOKUP_ASSIST": summary["lead_totals"]["needs_manual_lookup"] > 0,
        "ENABLE_FOLLOWUP_ACCELERATION": summary["matches_totals"]["pending"] > 0,
        "ENABLE_HUMAN_REVIEW": summary["lead_totals"]["opt_out"] > 0,
    }
    return flags


def _build_experiments(summary: dict[str, Any]) -> list[dict[str, Any]]:
    matches = summary["matches_totals"]
    lead_totals = summary["lead_totals"]
    experiments = [
        {
            "id": "subject_line_a_b_c",
            "status": "active",
            "hypothesis": "Short, benchmark-driven subject lines increase reply rate.",
            "variants": ["benchmark-first", "pain-first", "social-proof-first"],
            "metric": "reply_rate",
            "signal": round((matches["replied"] + matches["hot_rfq"] + 1) / max(1, matches["sent"] + 1), 3),
        },
        {
            "id": "followup_speed",
            "status": "active",
            "hypothesis": "Earlier follow-ups lift hot RFQ conversion.",
            "variants": ["24h", "48h", "72h"],
            "metric": "hot_rfq_share",
            "signal": round(matches["hot_rfq"] / max(1, matches["sent"]), 3),
        },
        {
            "id": "manual_lookup_prefixes",
            "status": "active",
            "hypothesis": "Better role-prefix guesses improve manual lookup yield.",
            "variants": ROLE_PREFIXES[:3] + ROLE_PREFIXES[3:],
            "metric": "exact_domain_match_rate",
            "signal": round(lead_totals["exact_domain_matches"] / max(1, lead_totals["needs_manual_lookup"] + 1), 3),
        },
        {
            "id": "brief_format",
            "status": "active",
            "hypothesis": "A compact brief with top actions increases operator response speed.",
            "variants": ["compact", "dense", "executive"],
            "metric": "time_to_action",
            "signal": 1.0 if summary["health"]["recent_evidence"] else 0.0,
        },
        {
            "id": "hot_lead_alert_threshold",
            "status": "active",
            "hypothesis": "Lower alert thresholds catch more high-intent leads earlier.",
            "variants": ["1", "2", "3"],
            "metric": "alerted_hot_leads",
            "signal": len(_safe_read_json(ALERTED_FILE, [])),
        },
    ]
    return experiments


def _build_backlog(summary: dict[str, Any]) -> list[dict[str, Any]]:
    lead_totals = summary["lead_totals"]
    matches = summary["matches_totals"]
    support = summary["support_intelligence"]

    backlog = [
        {
            "epic": "telemetry_bus",
            "priority": 1,
            "why": "Need one canonical event log for product, outreach, and outcomes.",
            "next_step": "Create event schema with source, entity, action, outcome, and persona.",
        },
        {
            "epic": "outcome_attribution",
            "priority": 1,
            "why": "We need to know which signal or content drives meetings and closed-won deals.",
            "next_step": "Link content_id -> lead_id -> meeting -> proposal -> win.",
        },
        {
            "epic": "customer_problem_memory",
            "priority": 1,
            "why": "Recurring pains should be stored as reusable product intelligence.",
            "next_step": "Convert support pain phrases into normalized problem clusters.",
        },
        {
            "epic": "next_best_action_engine",
            "priority": 1,
            "why": "The system should tell operators what to do next for each lead or customer.",
            "next_step": "Rank actions by urgency, intent, stage, and expected value.",
        },
        {
            "epic": "experiment_registry",
            "priority": 2,
            "why": "Prompt, subject, and follow-up variants need measurable versioning.",
            "next_step": "Track variant, metric, winner, and rollback notes.",
        },
        {
            "epic": "feature_flags_and_rollout",
            "priority": 2,
            "why": "New product ideas should ship behind flags and small rollouts.",
            "next_step": "Add per-tenant or per-persona rollout controls.",
        },
        {
            "epic": "support_intelligence",
            "priority": 2,
            "why": "Objections are product roadmap data.",
            "next_step": "Cluster objections by pricing, UX, integration, and trust.",
        },
        {
            "epic": "data_quality_guard",
            "priority": 2,
            "why": "Duplicate, invalid, and incomplete rows reduce automation quality.",
            "next_step": "Automate dedupe, missing-field scoring, and suppression hygiene.",
        },
        {
            "epic": "knowledge_graph",
            "priority": 3,
            "why": "Entity relationships will let Velrix infer patterns across people, companies, and pains.",
            "next_step": "Model company-person-problem-content-touchpoint relationships.",
        },
    ]

    if lead_totals["needs_manual_lookup"] > 0:
        backlog.insert(
            0,
            {
                "epic": "manual_lookup_acceleration",
                "priority": 1,
                "why": "There are lead rows that still need domain / email discovery.",
                "next_step": "Run discover_local.py and enrich missing domains.",
            },
        )

    if matches["hot_rfq"] > 0:
        backlog.insert(
            0,
            {
                "epic": "hot_rfq_fast_lane",
                "priority": 1,
                "why": "Hot RFQ rows require immediate follow-up.",
                "next_step": "Prioritize hot rows, shorten follow-up interval, and alert operator.",
            },
        )

    if support["reply_status"].get("OPT_OUT", 0) > 0:
        backlog.append(
            {
                "epic": "suppression_tightening",
                "priority": 1,
                "why": "Opt-outs should strengthen suppression and segmentation.",
                "next_step": "Refresh suppression list before the next send wave.",
            }
        )

    return backlog


def _build_next_actions(summary: dict[str, Any], experiments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    lead_totals = summary["lead_totals"]
    matches = summary["matches_totals"]
    actions: list[dict[str, Any]] = []

    if matches["hot_rfq"] > 0:
        actions.append(
            {
                "priority": 1,
                "action": "Follow up hottest RFQ now",
                "reason": f"{matches['hot_rfq']} hot RFQ rows are waiting.",
                "owner": "sales_ops",
            }
        )
    if lead_totals["needs_manual_lookup"] > 0:
        actions.append(
            {
                "priority": 1,
                "action": "Run domain / role email discovery",
                "reason": f"{lead_totals['needs_manual_lookup']} rows still need enrichment.",
                "owner": "research",
            }
        )
    if lead_totals["duplicate_emails"] or lead_totals["duplicate_domains"]:
        actions.append(
            {
                "priority": 2,
                "action": "Deduplicate lead sources",
                "reason": "Duplicate contacts and domains reduce campaign quality.",
                "owner": "data_ops",
            }
        )
    if summary["support_intelligence"]["reply_status"].get("OPT_OUT", 0) > 0:
        actions.append(
            {
                "priority": 1,
                "action": "Update suppression list immediately",
                "reason": "Opt-out rows should be blocked before the next send.",
                "owner": "compliance",
            }
        )

    best_experiment = experiments[0] if experiments else None
    if best_experiment:
        actions.append(
            {
                "priority": 3,
                "action": f"Review experiment {best_experiment['id']}",
                "reason": best_experiment["hypothesis"],
                "owner": "growth",
            }
        )

    if not actions:
        actions.append(
            {
                "priority": 3,
                "action": "Keep running the loop",
                "reason": "No urgent issues found; continue collecting signal.",
                "owner": "system",
            }
        )

    return actions


def _build_health(rows: dict[str, list[dict[str, str]]], summary: dict[str, Any]) -> dict[str, Any]:
    file_states = {
        "leads_ready": _file_state(LEADS_FILE).__dict__,
        "matches_ready": _file_state(MATCHES_FILE).__dict__,
        "candidates_review": _file_state(CANDIDATES_FILE).__dict__,
        "velrix_pipeline": _file_state(PIPELINE_FILE).__dict__,
        "alerted_hot_leads": _file_state(ALERTED_FILE).__dict__,
    }
    recent_evidence = []
    if (BASE_DIR / "evidence_exports").exists():
        recent_evidence = sorted(
            [p.name for p in (BASE_DIR / "evidence_exports").glob("*.json")],
            reverse=True,
        )[:3]

    return {
        "files": file_states,
        "recent_evidence": recent_evidence,
        "has_data": any(rows.values()),
        "summary_status": {
            "total_leads": summary["lead_totals"]["total_rows"],
            "sent": summary["matches_totals"]["sent"],
            "hot_rfq": summary["matches_totals"]["hot_rfq"],
        },
    }


def build_summary() -> dict[str, Any]:
    rows = _load_rows()
    leads = rows["leads"]
    matches = rows["matches"]
    candidates = rows["candidates"]
    pipeline = rows["pipeline"]
    suppression = _load_suppression()

    lead_status = _status_counts(leads, "status")
    match_send_status = _status_counts(matches, "send_status")
    match_reply_status = _status_counts(matches, "reply_status")
    match_follow_stage = _status_counts(matches, "follow_up_stage")

    total_rows = len(leads)
    total_emails = 0
    manual_lookup = 0
    exact_domain_matches = 0
    opt_out = 0
    missing_email = 0
    hot_rows = 0
    for row in leads:
        company, email, domain = _extract_record_identity(row)
        status = _clean(row.get("status", "")).upper()
        if not email and not domain:
            missing_email += 1
        if status == "NEEDS_MANUAL_LOOKUP":
            manual_lookup += 1
        if status == "HOT" or status == "RFQ_HOT":
            hot_rows += 1
        if status == "OPT_OUT":
            opt_out += 1
        if _clean(row.get("match_type", "")).upper() == "EXACT_DOMAIN_MATCH":
            exact_domain_matches += 1
        if email:
            total_emails += 1

    duplicates = _duplicate_stats(leads + matches + candidates + pipeline)

    candidates_summary = {
        "count": len(candidates),
        "high_confidence": sum(1 for row in candidates if _clean(row.get("confidence", "")).upper() == "HIGH"),
        "low_confidence": sum(1 for row in candidates if _clean(row.get("confidence", "")).upper().startswith("LOW")),
    }

    matches_totals = {
        "total_rows": len(matches),
        "sent": match_send_status.get("SENT", 0),
        "pending": len(matches) - match_send_status.get("SENT", 0),
        "hot_rfq": match_reply_status.get("RFQ_HOT", 0),
        "replied": match_reply_status.get("REPLIED", 0),
        "opt_out": match_reply_status.get("OPT_OUT", 0),
        "bounced": match_reply_status.get("BOUNCED", 0),
        "followup_stage_1": match_follow_stage.get("1", 0),
        "followup_stage_2": match_follow_stage.get("2", 0),
    }

    lead_totals = {
        "total_rows": total_rows,
        "with_email": total_emails,
        "missing_email": missing_email,
        "needs_manual_lookup": manual_lookup,
        "exact_domain_matches": exact_domain_matches,
        "opt_out": opt_out,
        "hot_rows": hot_rows,
        **duplicates,
    }

    summary = {
        "generated_at": _now_iso(),
        "lead_totals": lead_totals,
        "lead_status_breakdown": dict(lead_status),
        "matches_totals": matches_totals,
        "candidates_summary": candidates_summary,
        "pipeline_rows": len(pipeline),
        "suppression_count": len(suppression),
        "top_companies": _top_values(leads, ("company", "company_guess", "buyer_company"), 8),
        "top_domains": _top_values(leads + matches + candidates, ("domain", "website", "source_domain"), 8),
        "top_countries": _top_values(leads + matches, ("country", "buyer_country"), 8),
        "top_signals": _top_values(leads + matches, ("signal_type", "reply_status", "send_status"), 8),
        "support_intelligence": _build_support_intelligence(matches, leads),
    }
    summary["health"] = _build_health(rows, summary)
    return summary


def _build_memory(summary: dict[str, Any], experiments: list[dict[str, Any]], backlog: list[dict[str, Any]], actions: list[dict[str, Any]]) -> dict[str, Any]:
    lead_totals = summary["lead_totals"]
    matches = summary["matches_totals"]
    support = summary["support_intelligence"]

    dominant_signal = summary["top_signals"][0]["value"] if summary["top_signals"] else "UNKNOWN"
    dominant_country = summary["top_countries"][0]["value"] if summary["top_countries"] else "UNKNOWN"
    dominant_company = summary["top_companies"][0]["value"] if summary["top_companies"] else "UNKNOWN"

    recurring_pains = [item[0] for item in support["recurring_pains"][:5]] if support.get("recurring_pains") else []

    return {
        "updated_at": summary["generated_at"],
        "product_name": "Velrix Hunter",
        "current_focus": {
            "dominant_signal": dominant_signal,
            "dominant_country": dominant_country,
            "dominant_company": dominant_company,
            "hot_rfq": matches["hot_rfq"],
            "manual_lookup_queue": lead_totals["needs_manual_lookup"],
        },
        "recurring_problems": recurring_pains,
        "recommended_direction": (
            "Prioritize hot RFQ follow-up and domain enrichment"
            if matches["hot_rfq"] or lead_totals["needs_manual_lookup"]
            else "Continue collecting signal and testing message variants"
        ),
        "experiments": experiments[:5],
        "next_best_actions": actions[:5],
        "product_backlog": backlog[:8],
    }


def run_self_improver() -> dict[str, Any]:
    summary = build_summary()
    experiments = _build_experiments(summary)
    backlog = _build_backlog(summary)
    actions = _build_next_actions(summary, experiments)
    memory = _build_memory(summary, experiments, backlog, actions)
    flags = _build_feature_flags(summary)

    _safe_write_json(TELEMETRY_FILE, summary)
    _safe_write_json(MEMORY_FILE, memory)
    _safe_write_json(FLAGS_FILE, flags)
    _safe_write_json(EXPERIMENT_FILE, experiments)
    _safe_write_json(BACKLOG_FILE, backlog)
    _safe_write_json(ACTION_FILE, actions)
    _safe_write_json(HEALTH_FILE, summary["health"])
    _safe_write_json(SUPPORT_FILE, summary["support_intelligence"])

    cleanup = {
        "generated_at": summary["generated_at"],
        "dedupe_needed": summary["lead_totals"]["duplicate_emails"] > 0 or summary["lead_totals"]["duplicate_domains"] > 0,
        "missing_email_rows": summary["lead_totals"]["missing_email"],
        "suppression_count": summary["suppression_count"],
        "manual_lookup_rows": summary["lead_totals"]["needs_manual_lookup"],
        "recommended_actions": [
            "dedupe_email_and_domain_records",
            "refresh_suppression_list",
            "enrich_manual_lookup_records",
        ],
    }
    _safe_write_json(CLEANUP_FILE, cleanup)

    print(f"[Product Improver] Leads: {summary['lead_totals']['total_rows']} | Matches: {summary['matches_totals']['total_rows']} | Hot RFQ: {summary['matches_totals']['hot_rfq']} | Manual lookup: {summary['lead_totals']['needs_manual_lookup']}")
    print(f"[Product Improver] Memory, flags, experiments ve next-best-actions güncellendi.")
    return summary


if __name__ == "__main__":
    run_self_improver()
