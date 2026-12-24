from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(".")
PRODUCT_MEMORY_FILE = BASE_DIR / "product_memory.json"
TELEMETRY_BUS_FILE = BASE_DIR / "telemetry_bus.json"
TELEMETRY_EVENTS_FILE = BASE_DIR / "telemetry_events.csv"
OUTCOME_ATTRIBUTION_FILE = BASE_DIR / "outcome_attribution.json"
OUTCOME_LEARNINGS_FILE = BASE_DIR / "outcome_learnings.json"
REVENUE_MOMENTUM_FILE = BASE_DIR / "revenue_momentum.json"
FEATURE_FLAGS_FILE = BASE_DIR / "feature_flags.json"
EXPERIMENT_FILE = BASE_DIR / "experiment_registry.json"
BACKLOG_FILE = BASE_DIR / "product_backlog.json"
NEXT_ACTIONS_FILE = BASE_DIR / "next_best_actions.json"
HEALTH_FILE = BASE_DIR / "health_report.json"
SUPPORT_FILE = BASE_DIR / "support_intelligence.json"
CLEANUP_FILE = BASE_DIR / "cleanup_actions.json"
PRODUCT_DASHBOARD_JSON = BASE_DIR / "product_dashboard.json"
PRODUCT_DASHBOARD_MD = BASE_DIR / "product_dashboard.md"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _safe_read_text(path: Path, default: str = "") -> str:
    if not path.exists():
        return default
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return default


def _safe_read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        import csv

        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _count_by_key(rows: list[dict[str, str]], key: str) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for row in rows:
        value = str(row.get(key, "")).strip()
        if value:
            counter[value] += 1
    return dict(counter)


def _top_items(items: Any, limit: int = 5) -> list[dict[str, Any]]:
    if isinstance(items, dict):
        return [{"key": k, "value": v} for k, v in list(items.items())[:limit]]
    if isinstance(items, list):
        out = []
        for item in items[:limit]:
            if isinstance(item, dict):
                out.append(item)
            else:
                out.append({"value": item})
        return out
    return []


def _format_kv(title: str, value: Any) -> str:
    return f"- {title}: {value}"


def _render_section(title: str, lines: list[str]) -> str:
    body = "\n".join(lines) if lines else "- Veri yok"
    return f"## {title}\n{body}\n"


def build_dashboard() -> dict[str, Any]:
    memory = _safe_read_json(PRODUCT_MEMORY_FILE, {})
    telemetry = _safe_read_json(TELEMETRY_BUS_FILE, {})
    attribution = _safe_read_json(OUTCOME_ATTRIBUTION_FILE, {})
    learnings = _safe_read_json(OUTCOME_LEARNINGS_FILE, {})
    momentum = _safe_read_json(REVENUE_MOMENTUM_FILE, {})
    flags = _safe_read_json(FEATURE_FLAGS_FILE, {})
    experiments = _safe_read_json(EXPERIMENT_FILE, [])
    backlog = _safe_read_json(BACKLOG_FILE, [])
    actions = _safe_read_json(NEXT_ACTIONS_FILE, [])
    health = _safe_read_json(HEALTH_FILE, {})
    support = _safe_read_json(SUPPORT_FILE, {})
    cleanup = _safe_read_json(CLEANUP_FILE, {})
    raw_events = _safe_read_csv_rows(TELEMETRY_EVENTS_FILE)

    telemetry_counts = _count_by_key(raw_events, "event_type") if raw_events else {}
    source_counts = _count_by_key(raw_events, "source_file") if raw_events else {}

    dashboard = {
        "generated_at": _now_iso(),
        "memory": memory,
        "telemetry": telemetry,
        "telemetry_event_counts": telemetry_counts,
        "telemetry_source_counts": source_counts,
        "attribution": attribution,
        "learnings": learnings,
        "revenue_momentum": momentum,
        "feature_flags": flags,
        "experiments": experiments,
        "backlog": backlog,
        "next_actions": actions,
        "health": health,
        "support": support,
        "cleanup": cleanup,
        "summary": {
            "active_flags": sum(1 for v in flags.values() if bool(v)),
            "experiment_count": len(experiments) if isinstance(experiments, list) else 0,
            "backlog_count": len(backlog) if isinstance(backlog, list) else 0,
            "next_action_count": len(actions) if isinstance(actions, list) else 0,
            "telemetry_event_total": len(raw_events),
        },
    }
    return dashboard


def render_markdown(dashboard: dict[str, Any]) -> str:
    memory = dashboard.get("memory", {}) or {}
    telemetry = dashboard.get("telemetry", {}) or {}
    attribution = dashboard.get("attribution", {}) or {}
    learnings = dashboard.get("learnings", {}) or {}
    momentum = dashboard.get("revenue_momentum", {}) or {}
    flags = dashboard.get("feature_flags", {}) or {}
    experiments = dashboard.get("experiments", []) or []
    backlog = dashboard.get("backlog", []) or []
    actions = dashboard.get("next_actions", []) or []
    health = dashboard.get("health", {}) or {}
    support = dashboard.get("support", {}) or {}
    cleanup = dashboard.get("cleanup", {}) or {}

    top_problem = memory.get("recurring_problems", [])[:3]
    current_focus = memory.get("current_focus", {}) or {}
    telemetry_counts = dashboard.get("telemetry_event_counts", {}) or {}
    source_counts = dashboard.get("telemetry_source_counts", {}) or {}

    lines: list[str] = []
    lines.append(f"# Velrix Product Dashboard")
    lines.append(f"Generated at: {dashboard.get('generated_at', '')}")
    lines.append("")

    lines.append(_render_section(
        "Executive Snapshot",
        [
            _format_kv("Product", memory.get("product_name", "Velrix")),
            _format_kv("Dominant signal", current_focus.get("dominant_signal", "UNKNOWN")),
            _format_kv("Dominant country", current_focus.get("dominant_country", "UNKNOWN")),
            _format_kv("Dominant company", current_focus.get("dominant_company", "UNKNOWN")),
            _format_kv("Hot RFQ", current_focus.get("hot_rfq", 0)),
            _format_kv("Manual lookup queue", current_focus.get("manual_lookup_queue", 0)),
            _format_kv("Recommended direction", memory.get("recommended_direction", "")),
        ],
    ))

    lines.append(_render_section(
        "Telemetry",
        [
            _format_kv("Telemetry events", dashboard.get("summary", {}).get("telemetry_event_total", 0)),
            _format_kv("Top event types", telemetry_counts or "none"),
            _format_kv("Top sources", source_counts or "none"),
            _format_kv("Telemetry snapshot rows", telemetry.get("summary_status", {}).get("total_leads", 0)),
        ],
    ))

    lines.append(_render_section(
        "Attribution and Revenue Momentum",
        [
            _format_kv("Closed-won / proposal / meeting", attribution.get("conversion_summary", {})),
            _format_kv("Top attributed signals", attribution.get("top_signals", [])),
            _format_kv("Revenue momentum", momentum or {}),
            _format_kv("Learning notes", learnings or {}),
        ],
    ))

    lines.append(_render_section(
        "Feature Flags and Experiments",
        [
            _format_kv("Active flags", dashboard.get("summary", {}).get("active_flags", 0)),
            _format_kv("Flags", flags or {}),
            _format_kv("Experiments", _top_items(experiments, 6)),
        ],
    ))

    lines.append(_render_section(
        "Support Intelligence",
        [
            _format_kv("Recurring pains", support.get("recurring_pains", [])),
            _format_kv("Reply status", support.get("reply_status", {})),
            _format_kv("Send status", support.get("send_status", {})),
            _format_kv("Follow-up stage", support.get("follow_up_stage", {})),
        ],
    ))

    lines.append(_render_section(
        "Health and Cleanup",
        [
            _format_kv("Health", health or {}),
            _format_kv("Cleanup", cleanup or {}),
        ],
    ))

    lines.append(_render_section(
        "Next Best Actions",
        [
            f"- {item.get('priority', 3)} | {item.get('action', '')} | {item.get('reason', '')} | owner={item.get('owner', '')}"
            for item in actions[:8]
        ],
    ))

    lines.append(_render_section(
        "Backlog",
        [
            f"- P{item.get('priority', 3)} | {item.get('epic', '')} | {item.get('why', '')}"
            for item in backlog[:10]
        ],
    ))

    lines.append(_render_section(
        "Memory",
        [
            _format_kv("Recurring problems", top_problem),
            _format_kv("Latest experiments", memory.get("experiments", [])),
        ],
    ))

    return "\n".join(lines).strip() + "\n"


def run_dashboard() -> dict[str, Any]:
    dashboard = build_dashboard()
    PRODUCT_DASHBOARD_JSON.write_text(json.dumps(dashboard, ensure_ascii=False, indent=2), encoding="utf-8")
    PRODUCT_DASHBOARD_MD.write_text(render_markdown(dashboard), encoding="utf-8")
    print(
        f"[Product Dashboard] generated={dashboard['generated_at']} | "
        f"flags={dashboard['summary']['active_flags']} | "
        f"experiments={dashboard['summary']['experiment_count']} | "
        f"backlog={dashboard['summary']['backlog_count']}"
    )
    return dashboard


if __name__ == "__main__":
    run_dashboard()
