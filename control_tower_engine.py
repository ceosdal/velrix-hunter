from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(".")
OUTPUT_DIR = BASE_DIR / "product_outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ACTION_QUEUE_FILE = OUTPUT_DIR / "velrix_action_queue.csv"
AUTOSEND_LOG_FILE = OUTPUT_DIR / "velrix_autosend_log.csv"
REPLY_LOOP_UPDATES_FILE = OUTPUT_DIR / "velrix_reply_loop_updates.csv"
REPLY_LOOP_QUEUE_FILE = OUTPUT_DIR / "velrix_reply_loop_queue.csv"
REPLY_LOOP_HOT_FILE = OUTPUT_DIR / "velrix_reply_loop_hot_leads.csv"
REPLY_LOOP_BOUNCES_FILE = OUTPUT_DIR / "velrix_reply_loop_bounces.csv"
REPLY_LOOP_CRM_FILE = OUTPUT_DIR / "velrix_reply_loop_crm.csv"
ACCOUNT_MEMORY_FILE = OUTPUT_DIR / "velrix_account_memory.json"
PRODUCT_DASHBOARD_FILE = BASE_DIR / "product_dashboard.json"
HEALTH_FILE = BASE_DIR / "health_report.json"
CLEANUP_FILE = BASE_DIR / "cleanup_actions.json"
SUPPRESSION_FILE = BASE_DIR / "suppression_list.txt"

OUTPUT_BRIEF = OUTPUT_DIR / "velrix_control_tower_brief.md"
OUTPUT_QUEUE = OUTPUT_DIR / "velrix_control_tower_queue.csv"
OUTPUT_RETRY = OUTPUT_DIR / "velrix_control_tower_retry_queue.csv"
OUTPUT_DEAD = OUTPUT_DIR / "velrix_control_tower_dead_letter.csv"
OUTPUT_STALE = OUTPUT_DIR / "velrix_control_tower_stale_queue.csv"
OUTPUT_ALERTS = OUTPUT_DIR / "velrix_control_tower_alerts.txt"
OUTPUT_JSON = OUTPUT_DIR / "velrix_control_tower.json"

STALE_HOURS = int(os.environ.get("VELRIX_CONTROL_TOWER_STALE_HOURS", "8"))
RETRY_HOURS = int(os.environ.get("VELRIX_CONTROL_TOWER_RETRY_HOURS", "24"))
HOT_THRESHOLD = int(os.environ.get("VELRIX_CONTROL_TOWER_HOT_THRESHOLD", "80"))
MAX_RETRY_PER_RUN = int(os.environ.get("VELRIX_CONTROL_TOWER_MAX_RETRY", "40"))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _clean(value: Any) -> str:
    return str(value or "").strip()


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _safe_write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _parse_dt(raw: str) -> datetime | None:
    txt = _clean(raw)
    if not txt:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f%z",
    ):
        try:
            dt = datetime.strptime(txt, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except Exception:
            continue
    try:
        if txt.endswith("Z"):
            return datetime.fromisoformat(txt.replace("Z", "+00:00")).astimezone(timezone.utc)
        return datetime.fromisoformat(txt).astimezone(timezone.utc)
    except Exception:
        return None


def _read_suppression() -> set[str]:
    if not SUPPRESSION_FILE.exists():
        return set()
    try:
        with SUPPRESSION_FILE.open("r", encoding="utf-8") as f:
            return {line.strip().lower() for line in f if line.strip()}
    except Exception:
        return set()


def _age_hours(dt: datetime | None) -> float | None:
    if dt is None:
        return None
    return max(0.0, (_now() - dt).total_seconds() / 3600.0)


def _load_account_context() -> dict[str, Any]:
    return _safe_read_json(ACCOUNT_MEMORY_FILE, {}) if ACCOUNT_MEMORY_FILE.exists() else {}


def _derive_priority(row: dict[str, str]) -> float:
    priority_raw = _clean(row.get("priority_score", row.get("match_score", "0")))
    try:
        priority = float(priority_raw or 0)
    except ValueError:
        priority = 0.0
    action_type = _clean(row.get("action_type", "")).lower()
    if action_type == "hot_lead":
        priority += 25
    elif action_type == "proposal":
        priority += 10
    elif action_type == "meeting":
        priority += 8
    elif action_type == "payment_reminder":
        priority += 5
    return min(priority, 100.0)


def _normalize_source_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    rows.extend(_safe_read_csv(ACTION_QUEUE_FILE))
    rows.extend(_safe_read_csv(REPLY_LOOP_QUEUE_FILE))
    rows.extend(_safe_read_csv(REPLY_LOOP_CRM_FILE))
    rows.extend(_safe_read_csv(REPLY_LOOP_HOT_FILE))
    rows.extend(_safe_read_csv(REPLY_LOOP_BOUNCES_FILE))
    rows.extend(_safe_read_csv(AUTOSEND_LOG_FILE))
    rows.extend(_safe_read_csv(REPLY_LOOP_UPDATES_FILE))
    return rows


def _build_retry_rows(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    retry: list[dict[str, Any]] = []
    now = _now()
    for row in rows:
        action_type = _clean(row.get("action_type", row.get("task_type", row.get("reply_status", "")))).lower()
        status = _clean(row.get("status", row.get("send_status", row.get("reply_status", "")))).upper()
        due_at = _parse_dt(row.get("due_at", row.get("sent_at", row.get("reply_at", ""))))
        age = _age_hours(due_at)
        email_addr = _clean(row.get("email", row.get("buyer_email", ""))).lower()
        company = _clean(row.get("company", row.get("buyer_company", "Unknown Company")))
        priority = _derive_priority(row)

        needs_retry = False
        reason = ""
        if action_type in {"followup", "proposal", "meeting", "payment_reminder"} and status not in {"SENT", "DONE", "CLOSED"}:
            if age is not None and age >= RETRY_HOURS:
                needs_retry = True
                reason = f"action is older than {RETRY_HOURS}h and still not done"
        if action_type == "hot_lead" and priority >= HOT_THRESHOLD:
            needs_retry = True
            reason = f"hot lead priority >= {HOT_THRESHOLD}"
        if action_type == "crm_task" and status in {"READY", "OPEN", "PENDING"}:
            if age is not None and age >= STALE_HOURS:
                needs_retry = True
                reason = f"CRM task older than {STALE_HOURS}h"

        if needs_retry:
            retry.append(
                {
                    "company": company,
                    "email": email_addr,
                    "action_type": action_type or "retry",
                    "priority_score": round(priority, 2),
                    "due_at": row.get("due_at", row.get("sent_at", "")),
                    "reason": reason,
                    "source": row.get("source", "control_tower"),
                    "owner": row.get("owner", "velrix-autopilot"),
                }
            )

    retry.sort(key=lambda r: (r["priority_score"], r["due_at"]), reverse=True)
    deduped: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for row in retry:
        key = (row["company"], row["email"], row["action_type"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    return deduped[:MAX_RETRY_PER_RUN]


def _build_dead_letters(rows: list[dict[str, str]], suppression: set[str]) -> list[dict[str, Any]]:
    dead: list[dict[str, Any]] = []
    for row in rows:
        status = _clean(row.get("reply_status", row.get("send_result", row.get("status", "")))).upper()
        email_addr = _clean(row.get("email", row.get("buyer_email", ""))).lower()
        company = _clean(row.get("company", row.get("buyer_company", "Unknown Company")))
        if status in {"OPT_OUT", "BOUNCED", "BLOCKED"} or email_addr in suppression:
            dead.append(
                {
                    "company": company,
                    "email": email_addr,
                    "status": status or "SUPPRESSED",
                    "reason": "opt-out, bounce, or suppression list match",
                    "source": row.get("source", row.get("source_file", "")),
                }
            )
    # dedupe
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for row in dead:
        key = (row["company"], row["email"])
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def _build_stale_queue(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    stale: list[dict[str, Any]] = []
    for row in rows:
        due_at = _parse_dt(row.get("due_at", row.get("sent_at", row.get("reply_at", ""))))
        age = _age_hours(due_at)
        status = _clean(row.get("status", row.get("send_status", row.get("reply_status", "")))).upper()
        if age is None:
            continue
        if age >= STALE_HOURS and status not in {"SENT", "DONE", "CLOSED"}:
            stale.append(
                {
                    "company": _clean(row.get("company", row.get("buyer_company", "Unknown Company"))),
                    "email": _clean(row.get("email", row.get("buyer_email", ""))).lower(),
                    "status": status or "STALE",
                    "hours_old": round(age, 2),
                    "source": row.get("source", row.get("source_file", "")),
                    "note": row.get("body_hint", row.get("reason", "")),
                }
            )
    stale.sort(key=lambda r: r["hours_old"], reverse=True)
    return stale


def _build_health(rows: list[dict[str, str]], retry: list[dict[str, Any]], dead: list[dict[str, Any]], stale: list[dict[str, Any]], context: dict[str, Any]) -> dict[str, Any]:
    hot_count = sum(1 for r in rows if _clean(r.get("reply_status", "")).upper() == "RFQ_HOT")
    replied_count = sum(1 for r in rows if _clean(r.get("reply_status", "")).upper() == "REPLIED")
    opt_out_count = sum(1 for r in rows if _clean(r.get("reply_status", "")).upper() == "OPT_OUT")
    bounced_count = sum(1 for r in rows if _clean(r.get("reply_status", "")).upper() == "BOUNCED")
    sent_count = len(_safe_read_csv(AUTOSEND_LOG_FILE))
    action_count = len(_safe_read_csv(ACTION_QUEUE_FILE))
    account_count = len(context.get("accounts", {})) if isinstance(context, dict) else 0

    severity = "green"
    if dead or len(stale) > 15:
        severity = "yellow"
    if len(stale) > 40 or len(retry) > 30:
        severity = "orange"
    if len(retry) > 50 or bounced_count > 20:
        severity = "red"

    return {
        "generated_at": _now_iso(),
        "severity": severity,
        "counts": {
            "action_queue": action_count,
            "retry_candidates": len(retry),
            "dead_letters": len(dead),
            "stale_items": len(stale),
            "hot_replies": hot_count,
            "replied": replied_count,
            "opt_out": opt_out_count,
            "bounced": bounced_count,
            "sent": sent_count,
            "accounts_tracked": account_count,
            "suppression_count": len(_read_suppression()),
        },
        "thresholds": {
            "stale_hours": STALE_HOURS,
            "retry_hours": RETRY_HOURS,
            "hot_threshold": HOT_THRESHOLD,
            "max_retry_per_run": MAX_RETRY_PER_RUN,
        },
    }


def _cleanup_actions(retry: list[dict[str, Any]], dead: list[dict[str, Any]], stale: list[dict[str, Any]], health: dict[str, Any]) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    if retry:
        actions.append({
            "priority": 1,
            "action": "Retry top eligible queue items",
            "reason": f"{len(retry)} items are overdue or hot",
            "owner": "velrix-autopilot",
        })
    if dead:
        actions.append({
            "priority": 1,
            "action": "Review suppression / dead-letter records",
            "reason": f"{len(dead)} items are now dead-letter or suppressed",
            "owner": "velrix-autopilot",
        })
    if stale:
        actions.append({
            "priority": 2,
            "action": "Refresh stale CRM tasks and follow-ups",
            "reason": f"{len(stale)} stale items exceed {health.get('thresholds', {}).get('stale_hours', STALE_HOURS)}h",
            "owner": "velrix-autopilot",
        })
    if health.get("severity") in {"orange", "red"}:
        actions.append({
            "priority": 1,
            "action": "Escalate health alert",
            "reason": f"control tower severity is {health.get('severity')}",
            "owner": "velrix-autopilot",
        })
    if not actions:
        actions.append({
            "priority": 3,
            "action": "Continue normal 15m pipeline",
            "reason": "no stale, retry, or dead-letter items detected",
            "owner": "velrix-autopilot",
        })
    return actions


def main() -> None:
    source_rows = _normalize_source_rows()
    suppression = _read_suppression()
    context = _load_account_context()

    retry_rows = _build_retry_rows(source_rows)
    dead_rows = _build_dead_letters(source_rows, suppression)
    stale_rows = _build_stale_queue(source_rows)
    health = _build_health(source_rows, retry_rows, dead_rows, stale_rows, context)
    cleanup_actions = _cleanup_actions(retry_rows, dead_rows, stale_rows, health)

    retry_fields = ["company", "email", "action_type", "priority_score", "due_at", "reason", "source", "owner"]
    dead_fields = ["company", "email", "status", "reason", "source"]
    stale_fields = ["company", "email", "status", "hours_old", "source", "note"]
    queue_fields = ["company", "email", "action_type", "priority_score", "due_at", "reason", "source", "owner"]

    _safe_write_csv(OUTPUT_RETRY, retry_fields, retry_rows)
    _safe_write_csv(OUTPUT_DEAD, dead_fields, dead_rows)
    _safe_write_csv(OUTPUT_STALE, stale_fields, stale_rows)
    _safe_write_csv(OUTPUT_QUEUE, queue_fields, retry_rows + stale_rows[: max(0, min(10, len(stale_rows)))])
    _safe_write_json(OUTPUT_JSON, {
        "generated_at": _now_iso(),
        "retry_rows": retry_rows,
        "dead_rows": dead_rows,
        "stale_rows": stale_rows,
        "health": health,
        "cleanup_actions": cleanup_actions,
    })
    _safe_write_json(HEALTH_FILE, health)
    _safe_write_json(CLEANUP_FILE, cleanup_actions)

    brief_lines = [
        "# Velrix Control Tower",
        "",
        f"Generated at: `{health['generated_at']}`",
        f"Severity: **{health['severity']}**",
        "",
        "## Counts",
    ]
    for key, value in health["counts"].items():
        brief_lines.append(f"- {key}: {value}")
    brief_lines.extend([
        "",
        "## Recommended cleanup",
    ])
    for item in cleanup_actions:
        brief_lines.append(f"- P{item['priority']} | {item['action']} | {item['reason']}")
    _safe_write_text(OUTPUT_BRIEF, "\n".join(brief_lines).rstrip() + "\n")
    _safe_write_text(OUTPUT_ALERTS, "\n".join([f"{item['action']} :: {item['reason']}" for item in cleanup_actions]).rstrip() + "\n")

    print(
        f"[control-tower] severity={health['severity']} | retry={len(retry_rows)} | dead={len(dead_rows)} | stale={len(stale_rows)}"
    )


if __name__ == "__main__":
    main()
