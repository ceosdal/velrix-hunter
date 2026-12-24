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
ALERTED_FILE = BASE_DIR / "alerted_hot_leads.json"
EVIDENCE_DIR = BASE_DIR / "evidence_exports"
OUTBOX_DIR = BASE_DIR / "outbox_eml"
FOLLOWUP_DIR = BASE_DIR / "outbox_followup_eml"
TELEMETRY_FILE = BASE_DIR / "telemetry_bus.json"
EVENTS_FILE = BASE_DIR / "telemetry_events.csv"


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


def _file_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"exists": False, "rows": 0, "updated_at": None}
    rows = 0
    if path.suffix.lower() == ".csv":
        rows = len(_safe_read_csv(path))
    try:
        updated_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
    except Exception:
        updated_at = None
    return {"exists": True, "rows": rows, "updated_at": updated_at}


def _load_rows() -> dict[str, list[dict[str, str]]]:
    return {
        "leads": _safe_read_csv(LEADS_FILE),
        "matches": _safe_read_csv(MATCHES_FILE),
        "candidates": _safe_read_csv(CANDIDATES_FILE),
        "pipeline": _safe_read_csv(PIPELINE_FILE),
    }


def _record_event(
    event_type: str,
    source_file: str,
    entity_id: str,
    company: str,
    domain: str,
    stage: str,
    outcome: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "event_id": f"{event_type}:{entity_id or company or domain}:{stage}:{outcome}",
        "timestamp": _now_iso(),
        "event_type": event_type,
        "source_file": source_file,
        "entity_id": entity_id,
        "company": company,
        "domain": domain,
        "stage": stage,
        "outcome": outcome,
        "metadata": metadata or {},
    }


def _domain_from_row(row: dict[str, str]) -> str:
    for key in ("domain", "website", "source_domain"):
        v = _clean(row.get(key, ""))
        if v:
            return v.lower()
    email = _clean(row.get("email_found") or row.get("email") or row.get("candidate_email") or row.get("buyer_email"))
    if "@" in email:
        return email.split("@", 1)[1].lower()
    return ""


def _company_from_row(row: dict[str, str]) -> str:
    for key in ("buyer_company", "company", "company_guess", "company_name"):
        v = _clean(row.get(key, ""))
        if v:
            return v
    return ""


def _row_identity(row: dict[str, str]) -> str:
    return _clean(
        row.get("email_found")
        or row.get("email")
        or row.get("candidate_email")
        or row.get("buyer_email")
        or row.get("domain")
        or row.get("website")
        or row.get("company")
        or row.get("company_guess")
    ).lower()


def _build_events() -> list[dict[str, Any]]:
    rows = _load_rows()
    events: list[dict[str, Any]] = []

    for row in rows["leads"]:
        company = _company_from_row(row)
        domain = _domain_from_row(row)
        identity = _row_identity(row)
        status = _clean(row.get("status", "")).upper() or "UNKNOWN"
        signal = _clean(row.get("signal_type", "")).upper() or "UNKNOWN"
        events.append(
            _record_event(
                "lead_record",
                str(LEADS_FILE),
                identity,
                company,
                domain,
                status,
                signal,
                {
                    "country": _clean(row.get("country", "")),
                    "signal_detail": _clean(row.get("signal_detail", "")),
                    "match_type": _clean(row.get("match_type", "")),
                },
            )
        )

    for row in rows["matches"]:
        company = _company_from_row(row)
        domain = _domain_from_row(row)
        identity = _row_identity(row)
        send_status = _clean(row.get("send_status", "")).upper() or "UNKNOWN"
        reply_status = _clean(row.get("reply_status", "")).upper() or "UNKNOWN"
        follow_stage = _clean(row.get("follow_up_stage", "")).upper() or "0"
        events.append(
            _record_event(
                "match_record",
                str(MATCHES_FILE),
                identity,
                company,
                domain,
                f"followup_{follow_stage}",
                reply_status,
                {
                    "send_status": send_status,
                    "buyer_email": _clean(row.get("buyer_email", "")),
                    "buyer_company": _clean(row.get("buyer_company", "")),
                    "thread_id": _clean(row.get("thread_id", "")),
                },
            )
        )

    for row in rows["candidates"]:
        company = _company_from_row(row)
        domain = _domain_from_row(row)
        identity = _row_identity(row)
        confidence = _clean(row.get("confidence", "")).upper() or "UNKNOWN"
        events.append(
            _record_event(
                "candidate_record",
                str(CANDIDATES_FILE),
                identity,
                company,
                domain,
                confidence,
                _clean(row.get("match_type", "")).upper() or "CANDIDATE",
                {
                    "candidate_email": _clean(row.get("candidate_email", "")),
                    "discovered_at": _clean(row.get("discovered_at", "")),
                },
            )
        )

    for row in rows["pipeline"]:
        company = _company_from_row(row)
        domain = _domain_from_row(row)
        identity = _row_identity(row)
        events.append(
            _record_event(
                "pipeline_record",
                str(PIPELINE_FILE),
                identity,
                company,
                domain,
                _clean(row.get("status", "")).upper() or "PIPELINE",
                _clean(row.get("signal_type", "")).upper() or "READY",
                {
                    "email_subject": _clean(row.get("email_subject", "")),
                    "email_length": len(_clean(row.get("email_body", ""))),
                    "date_added": _clean(row.get("date_added", "")),
                },
            )
        )

    alerted = _safe_read_json(ALERTED_FILE, [])
    for item in alerted:
        if not isinstance(item, dict):
            continue
        events.append(
            _record_event(
                "hot_alert",
                str(ALERTED_FILE),
                _clean(item.get("lead_id") or item.get("email") or item.get("domain") or item.get("company") or ""),
                _clean(item.get("company") or item.get("buyer_company") or ""),
                _clean(item.get("domain") or item.get("source_domain") or ""),
                _clean(item.get("follow_up_stage") or "HOT").upper(),
                _clean(item.get("status") or "ALERTED").upper(),
                item,
            )
        )

    for evidence_path in sorted(EVIDENCE_DIR.glob("*.json"), reverse=True)[:10]:
        payload = _safe_read_json(evidence_path, {})
        events.append(
            _record_event(
                "evidence_snapshot",
                str(evidence_path),
                evidence_path.stem,
                "",
                "",
                "evidence",
                "snapshot",
                payload if isinstance(payload, dict) else {"value": payload},
            )
        )

    for directory, event_type in ((OUTBOX_DIR, "outbox_email"), (FOLLOWUP_DIR, "followup_email")):
        if not directory.exists():
            continue
        for file in sorted(directory.glob("*.eml"), reverse=True)[:20]:
            events.append(
                _record_event(
                    event_type,
                    str(file),
                    file.stem,
                    "",
                    "",
                    "queued",
                    "draft",
                    {"file_size": file.stat().st_size},
                )
            )

    return events


def build_telemetry_bus() -> dict[str, Any]:
    rows = _load_rows()
    events = _build_events()

    event_counts = Counter(event["event_type"] for event in events)
    stage_counts = Counter(event["stage"] for event in events)
    outcome_counts = Counter(event["outcome"] for event in events)
    source_counts = Counter(event["source_file"] for event in events)
    company_counts = Counter(event["company"] for event in events if event["company"])
    domain_counts = Counter(event["domain"] for event in events if event["domain"])
    signal_counts = Counter(event["outcome"] for event in events if event["event_type"] == "lead_record")

    latest_by_identity: dict[str, dict[str, Any]] = {}
    for event in events:
        identity = event["entity_id"] or event["domain"] or event["company"]
        if identity and identity not in latest_by_identity:
            latest_by_identity[identity] = event

    bus = {
        "generated_at": _now_iso(),
        "file_states": {
            "leads_ready": _file_state(LEADS_FILE),
            "matches_ready": _file_state(MATCHES_FILE),
            "candidates_review": _file_state(CANDIDATES_FILE),
            "velrix_pipeline": _file_state(PIPELINE_FILE),
            "alerted_hot_leads": _file_state(ALERTED_FILE),
        },
        "row_counts": {name: len(value) for name, value in rows.items()},
        "event_counts": dict(event_counts),
        "stage_counts": dict(stage_counts),
        "outcome_counts": dict(outcome_counts),
        "source_counts": dict(source_counts),
        "top_companies": [{"company": k, "count": v} for k, v in company_counts.most_common(10)],
        "top_domains": [{"domain": k, "count": v} for k, v in domain_counts.most_common(10)],
        "lead_signal_counts": dict(signal_counts),
        "latest_by_identity": list(latest_by_identity.values())[:50],
        "summary": {
            "total_events": len(events),
            "unique_entities": len(latest_by_identity),
            "hot_events": sum(1 for e in events if "HOT" in e["stage"] or "HOT" in e["outcome"]),
            "manual_lookup_needed": sum(1 for e in events if e["stage"] == "NEEDS_MANUAL_LOOKUP"),
        },
    }

    _safe_write_json(TELEMETRY_FILE, bus)

    with EVENTS_FILE.open("w", encoding="utf-8", newline="") as f:
        fieldnames = ["timestamp", "event_type", "source_file", "entity_id", "company", "domain", "stage", "outcome", "metadata"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for event in events:
            writer.writerow(
                {
                    "timestamp": event["timestamp"],
                    "event_type": event["event_type"],
                    "source_file": event["source_file"],
                    "entity_id": event["entity_id"],
                    "company": event["company"],
                    "domain": event["domain"],
                    "stage": event["stage"],
                    "outcome": event["outcome"],
                    "metadata": json.dumps(event["metadata"], ensure_ascii=False),
                }
            )

    print(
        f"[Telemetry Bus] events={len(events)} | entities={bus['summary']['unique_entities']} | hot={bus['summary']['hot_events']} | manual_lookup={bus['summary']['manual_lookup_needed']}"
    )
    return bus


if __name__ == "__main__":
    build_telemetry_bus()
