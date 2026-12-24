from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(".")
OUTPUT_DIR = BASE_DIR / "product_outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LEAD_QUERIES_FILE = BASE_DIR / "lead_queries.json"
LEAD_POOL_JSON = OUTPUT_DIR / "lead_pool.json"
WATCHDOG_JSON = OUTPUT_DIR / "velrix_watchdog.json"
CONTROL_TOWER_JSON = OUTPUT_DIR / "velrix_control_tower.json"
AUTOSEND_LOG = OUTPUT_DIR / "velrix_autosend_log.csv"
REPLY_LOOP_UPDATES = OUTPUT_DIR / "velrix_reply_loop_updates.csv"
ACCOUNT_MEMORY_JSON = OUTPUT_DIR / "velrix_account_memory.json"
OBJECTION_JSON = OUTPUT_DIR / "velrix_objection_learning.json"

PLAN_JSON = OUTPUT_DIR / "platform_self_dev_plan.json"
BACKLOG_CSV = OUTPUT_DIR / "platform_self_dev_backlog.csv"
BRIEF_MD = OUTPUT_DIR / "platform_self_dev_brief.md"
PATCH_PLAN_MD = OUTPUT_DIR / "platform_self_dev_patch_plan.md"
CHANGES_TXT = OUTPUT_DIR / "platform_self_dev_changes.txt"

TARGET_QUERY_COUNT = 20
MIN_BUYER_COUNT = 50
MIN_SUPPLIER_COUNT = 50

BUYER_GROWTH_BANK = [
    {
        "label": "Industrial automation buyers",
        "query": "industrial automation buyer Europe PLC robotics controls supplier",
        "countries": ["Germany", "Italy", "France", "Netherlands"],
        "keywords": ["automation", "PLC", "robotics", "controls", "supplier"],
    },
    {
        "label": "HVAC buyers",
        "query": "HVAC procurement buyer Europe climate systems supplier",
        "countries": ["Germany", "France", "Italy", "Spain"],
        "keywords": ["HVAC", "climate", "ventilation", "heating", "cooling"],
    },
    {
        "label": "Renewable energy buyers",
        "query": "renewable energy procurement buyer Europe solar wind supplier",
        "countries": ["Germany", "Spain", "Portugal", "Netherlands"],
        "keywords": ["renewable", "solar", "wind", "inverter", "components"],
    },
    {
        "label": "Warehouse equipment buyers",
        "query": "warehouse equipment buyer Europe racking conveyor supplier",
        "countries": ["Germany", "Poland", "Netherlands", "Belgium"],
        "keywords": ["warehouse", "racking", "conveyor", "material handling", "logistics"],
    },
    {
        "label": "Agricultural machinery buyers",
        "query": "agricultural machinery buyer Europe equipment supplier",
        "countries": ["Germany", "France", "Italy", "Poland"],
        "keywords": ["agricultural", "tractor", "harvester", "machinery", "equipment"],
    },
    {
        "label": "Packaging machinery buyers",
        "query": "packaging machinery buyer Europe automation supplier",
        "countries": ["Germany", "Italy", "France", "Spain"],
        "keywords": ["packaging machinery", "automation", "filling", "labeling", "carton"],
    },
    {
        "label": "Measurement buyers",
        "query": "measurement instrumentation buyer Europe sensors supplier",
        "countries": ["Germany", "Switzerland", "France", "Austria"],
        "keywords": ["measurement", "instrumentation", "sensor", "calibration", "test"],
    },
    {
        "label": "Food machinery buyers",
        "query": "food machinery procurement buyer Europe industrial equipment supplier",
        "countries": ["Germany", "France", "Italy", "Spain"],
        "keywords": ["food machinery", "processing", "industrial equipment", "hygienic", "line"],
    },
    {
        "label": "Cable harness buyers",
        "query": "cable harness procurement buyer Europe electrical assembly supplier",
        "countries": ["Germany", "Poland", "Czech Republic", "Romania"],
        "keywords": ["cable harness", "wire", "electrical assembly", "OEM", "wiring"],
    },
    {
        "label": "Rail equipment buyers",
        "query": "rail equipment procurement buyer Europe supplier",
        "countries": ["Germany", "France", "Austria", "Poland"],
        "keywords": ["rail", "rolling stock", "track", "maintenance", "supplier"],
    },
]

SUPPLIER_GROWTH_BANK = [
    {
        "label": "Turkish industrial automation",
        "query": "Turkey industrial automation manufacturer PLC panel robotics supplier",
        "regions": ["Istanbul", "Kocaeli", "Bursa", "Izmir"],
        "keywords": ["automation", "PLC", "panel", "robotics", "manufacturer"],
    },
    {
        "label": "Turkish HVAC suppliers",
        "query": "Turkey HVAC manufacturer climate control supplier",
        "regions": ["Istanbul", "Kocaeli", "Bursa", "Ankara"],
        "keywords": ["HVAC", "climate", "ventilation", "heating", "cooling"],
    },
    {
        "label": "Turkish renewable components",
        "query": "Turkey renewable energy components manufacturer solar inverter supplier",
        "regions": ["Istanbul", "Izmir", "Ankara", "Konya"],
        "keywords": ["renewable", "solar", "inverter", "energy", "supplier"],
    },
    {
        "label": "Turkish warehouse equipment",
        "query": "Turkey warehouse equipment manufacturer conveyor racking supplier",
        "regions": ["Istanbul", "Kocaeli", "Bursa", "Izmir"],
        "keywords": ["warehouse", "conveyor", "racking", "material handling", "supplier"],
    },
    {
        "label": "Turkish agricultural machinery",
        "query": "Turkey agricultural machinery manufacturer supplier",
        "regions": ["Konya", "Ankara", "Bursa", "Izmir"],
        "keywords": ["agricultural", "tractor", "harvester", "machinery", "manufacturer"],
    },
    {
        "label": "Turkish packaging machinery",
        "query": "Turkey packaging machinery manufacturer filling labeling carton supplier",
        "regions": ["Istanbul", "Bursa", "Kocaeli", "Izmir"],
        "keywords": ["packaging machinery", "filling", "labeling", "carton", "manufacturer"],
    },
    {
        "label": "Turkish sensor assembly",
        "query": "Turkey sensor assembly electronics measurement manufacturer supplier",
        "regions": ["Istanbul", "Kocaeli", "Ankara", "Izmir"],
        "keywords": ["sensor", "measurement", "electronics", "assembly", "manufacturer"],
    },
    {
        "label": "Turkish food machinery",
        "query": "Turkey food machinery manufacturer hygienic processing supplier",
        "regions": ["Istanbul", "Konya", "Mersin", "Gaziantep"],
        "keywords": ["food machinery", "processing", "hygienic", "industrial", "supplier"],
    },
    {
        "label": "Turkish cable harness",
        "query": "Turkey cable harness manufacturer wire assembly supplier",
        "regions": ["Bursa", "Kocaeli", "Istanbul", "Tekirdag"],
        "keywords": ["cable harness", "wire", "electrical assembly", "OEM", "supplier"],
    },
    {
        "label": "Turkish metal forging",
        "query": "Turkey metal forging casting machining supplier",
        "regions": ["Kocaeli", "Bursa", "Konya", "Ankara"],
        "keywords": ["forging", "casting", "machining", "metal", "supplier"],
    },
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _safe_read_text(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        try:
            return path.read_text(encoding="utf-8-sig")
        except Exception:
            return ""


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            return default


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _safe_write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _safe_read_csv_count(path: Path) -> int:
    if not path.exists():
        return 0
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return sum(1 for _ in csv.DictReader(f))
    except Exception:
        return 0


def _normalize_entry(entry: Any) -> str:
    if isinstance(entry, str):
        return _clean(entry)
    if isinstance(entry, dict):
        parts: list[str] = []
        for key in ("query", "label"):
            value = _clean(entry.get(key))
            if value:
                parts.append(value)
        for key in ("countries", "regions", "keywords"):
            value = entry.get(key)
            if isinstance(value, list):
                parts.extend(_clean(item) for item in value if _clean(item))
        if not parts:
            parts.extend(_clean(v) for v in entry.values() if _clean(v))
        return _clean(" ".join(parts))
    return _clean(entry)


def _entry_key(entry: Any) -> str:
    return _normalize_entry(entry).lower()


def _load_query_payload() -> dict[str, Any]:
    payload = _safe_read_json(LEAD_QUERIES_FILE, {})
    if not isinstance(payload, dict):
        payload = {}
    return payload


def _load_existing_lists(payload: dict[str, Any]) -> tuple[list[Any], list[Any], dict[str, Any], list[str]]:
    buyer_entries = payload.get("buyer_queries") or payload.get("buyers") or []
    supplier_entries = payload.get("supplier_queries") or payload.get("suppliers") or []
    rules = payload.get("rules") if isinstance(payload.get("rules"), dict) else {}
    blacklist_hints = payload.get("blacklist_hints") if isinstance(payload.get("blacklist_hints"), list) else []
    return list(buyer_entries), list(supplier_entries), rules, [str(item) for item in blacklist_hints if str(item).strip()]


def _load_counts() -> dict[str, int]:
    payload = _safe_read_json(LEAD_POOL_JSON, {})
    buyers_count = 0
    suppliers_count = 0
    if isinstance(payload, dict):
        buyers_count = int(payload.get("buyers_count", 0) or len(payload.get("buyers", []) or []))
        suppliers_count = int(payload.get("suppliers_count", 0) or len(payload.get("suppliers", []) or []))
    if buyers_count == 0:
        buyers_count = _safe_read_csv_count(BASE_DIR / "buyers.csv")
    if suppliers_count == 0:
        suppliers_count = _safe_read_csv_count(BASE_DIR / "suppliers.csv")
    return {"buyers_count": buyers_count, "suppliers_count": suppliers_count}


def _load_health() -> dict[str, Any]:
    watchdog = _safe_read_json(WATCHDOG_JSON, {})
    tower = _safe_read_json(CONTROL_TOWER_JSON, {})
    severity = "green"
    if isinstance(watchdog, dict):
        severity = str(watchdog.get("severity") or "green").lower()
    health = {
        "watchdog_severity": severity,
        "watchdog_summary": watchdog.get("summary", {}) if isinstance(watchdog, dict) else {},
        "control_tower_summary": tower.get("summary", {}) if isinstance(tower, dict) else {},
    }
    return health


def _merge_entries(existing: list[Any], additions: list[dict[str, Any]]) -> tuple[list[Any], list[dict[str, Any]]]:
    merged = list(existing)
    seen = {_entry_key(entry) for entry in merged if _entry_key(entry)}
    added: list[dict[str, Any]] = []
    for item in additions:
        key = _entry_key(item)
        if not key or key in seen:
            continue
        merged.append(item)
        seen.add(key)
        added.append(item)
    return merged, added


def _select_growth(additions_bank: list[dict[str, Any]], existing: list[Any], target_total: int) -> list[dict[str, Any]]:
    current_total = len(existing)
    needed = max(0, target_total - current_total)
    selected: list[dict[str, Any]] = []
    seen = {_entry_key(entry) for entry in existing if _entry_key(entry)}
    for item in additions_bank:
        if len(selected) >= needed:
            break
        key = _entry_key(item)
        if not key or key in seen:
            continue
        selected.append(item)
        seen.add(key)
    return selected


def _build_backlog(
    counts: dict[str, int],
    health: dict[str, Any],
    buyer_added: list[dict[str, Any]],
    supplier_added: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    backlog: list[dict[str, Any]] = []
    severity = str(health.get("watchdog_severity") or "green")

    backlog.append(
        {
            "area": "lead_queries",
            "priority": 100 if counts["buyers_count"] < MIN_BUYER_COUNT or counts["suppliers_count"] < MIN_SUPPLIER_COUNT else 70,
            "title": "Expand query bank for buyer and supplier coverage",
            "action": f"Added {len(buyer_added)} buyer and {len(supplier_added)} supplier growth queries.",
            "reason": "More search seeds increase the chance of finding relevant firms.",
            "file_hint": "lead_queries.json",
        }
    )
    backlog.append(
        {
            "area": "self_healing",
            "priority": 95 if severity != "green" else 60,
            "title": "Keep watchdog and control tower aligned",
            "action": "Review stale, retry, and dead-letter outputs before the next run.",
            "reason": f"Current watchdog severity is {severity}.",
            "file_hint": "product_outputs/velrix_watchdog.json",
        }
    )
    backlog.append(
        {
            "area": "platform_automation",
            "priority": 90,
            "title": "Keep autopilot self-updating",
            "action": "Let the self-dev step refresh the query bank before lead expansion.",
            "reason": "The next cycle should start with a better seed set.",
            "file_hint": ".github/workflows/velrix_hunter.yml",
        }
    )
    backlog.append(
        {
            "area": "product_feedback",
            "priority": 80,
            "title": "Convert telemetry into backlog",
            "action": "Use reply-loop and account-memory signals to guide follow-up changes.",
            "reason": "Learning should feed back into the platform every cycle.",
            "file_hint": "product_outputs/velrix_reply_loop_updates.csv",
        }
    )
    backlog.append(
        {
            "area": "release_ready",
            "priority": 75,
            "title": "Preserve deterministic outputs",
            "action": "Keep patch plans, CSVs, and JSON outputs idempotent across runs.",
            "reason": "Stable artifacts make GitHub Actions reliable.",
            "file_hint": "platform_self_dev_plan.json",
        }
    )
    backlog.sort(key=lambda row: row["priority"], reverse=True)
    for idx, row in enumerate(backlog, start=1):
        row["rank"] = idx
    return backlog


def _render_brief(
    counts: dict[str, int],
    health: dict[str, Any],
    buyer_added: list[dict[str, Any]],
    supplier_added: list[dict[str, Any]],
) -> str:
    severity = str(health.get("watchdog_severity") or "green")
    lines = [
        "# Velrix Platform Self-Dev Brief",
        "",
        f"Generated at: `{_now_iso()}`",
        f"Watchdog severity: **{severity}**",
        "",
        "## Current lead pool",
        f"- buyers: **{counts['buyers_count']}**",
        f"- suppliers: **{counts['suppliers_count']}**",
        "",
        "## Added growth seeds",
        f"- buyer queries added: **{len(buyer_added)}**",
        f"- supplier queries added: **{len(supplier_added)}**",
        "",
        "## What the platform self-dev step does",
        "- reads platform health, lead counts, and current query coverage",
        "- appends new buyer/supplier search seeds when coverage is thin",
        "- rewrites `lead_queries.json` so the next cycle expands smarter",
        "- writes a backlog for the next code and product iteration",
    ]
    return "\n".join(lines) + "\n"


def _render_patch_plan(buyer_added: list[dict[str, Any]], supplier_added: list[dict[str, Any]], severity: str) -> str:
    lines = [
        "# Platform Self-Dev Patch Plan",
        "",
        f"Watchdog severity: `{severity}`",
        "",
        "## Query bank growth",
    ]
    for item in buyer_added:
        lines.append(f"- Buyer: {item['label']} → `{item['query']}`")
    for item in supplier_added:
        lines.append(f"- Supplier: {item['label']} → `{item['query']}`")
    lines.extend([
        "",
        "## Next code-level follow ups",
        "- keep lead_expander accepting structured dict seeds",
        "- keep the autopilot workflow running the self-dev step before lead expansion",
        "- keep health watchdog outputs fresh so stale files do not hide failures",
    ])
    return "\n".join(lines) + "\n"


def _render_changes(buyer_added: list[dict[str, Any]], supplier_added: list[dict[str, Any]]) -> str:
    lines = [
        f"{_now_iso()} | added buyer queries: {len(buyer_added)} | added supplier queries: {len(supplier_added)}",
    ]
    for item in buyer_added:
        lines.append(f"BUYER | {item['label']} | {item['query']}")
    for item in supplier_added:
        lines.append(f"SUPPLIER | {item['label']} | {item['query']}")
    return "\n".join(lines) + "\n"


def main() -> None:
    payload = _load_query_payload()
    buyer_existing, supplier_existing, rules, blacklist_hints = _load_existing_lists(payload)
    counts = _load_counts()
    health = _load_health()
    severity = str(health.get("watchdog_severity") or "green")

    buyer_target = TARGET_QUERY_COUNT if counts["buyers_count"] < MIN_BUYER_COUNT or severity != "green" else max(len(buyer_existing), 18)
    supplier_target = TARGET_QUERY_COUNT if counts["suppliers_count"] < MIN_SUPPLIER_COUNT or severity != "green" else max(len(supplier_existing), 18)

    buyer_additions = _select_growth(BUYER_GROWTH_BANK, buyer_existing, buyer_target)
    supplier_additions = _select_growth(SUPPLIER_GROWTH_BANK, supplier_existing, supplier_target)

    merged_buyers, added_buyers = _merge_entries(buyer_existing, buyer_additions)
    merged_suppliers, added_suppliers = _merge_entries(supplier_existing, supplier_additions)

    changed = bool(added_buyers or added_suppliers)
    if changed:
        updated_payload = {
            "buyer_queries": merged_buyers,
            "supplier_queries": merged_suppliers,
            "rules": rules or {
                "min_buyers": MIN_BUYER_COUNT,
                "min_suppliers": MIN_SUPPLIER_COUNT,
                "max_results_per_query": 8,
                "prefer_public_contact_pages": True,
                "prefer_company_websites": True,
                "skip_blacklisted_domains": True,
                "require_business_relevance": True,
            },
            "blacklist_hints": blacklist_hints
            or ["gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "example.com"],
        }
        _safe_write_json(LEAD_QUERIES_FILE, updated_payload)

    backlog = _build_backlog(counts, health, added_buyers, added_suppliers)
    plan = {
        "generated_at": _now_iso(),
        "watchdog_severity": severity,
        "counts_before": counts,
        "query_counts_before": {
            "buyers": len(buyer_existing),
            "suppliers": len(supplier_existing),
        },
        "query_counts_after": {
            "buyers": len(merged_buyers),
            "suppliers": len(merged_suppliers),
        },
        "added_queries": {
            "buyers": [item["label"] for item in added_buyers],
            "suppliers": [item["label"] for item in added_suppliers],
        },
        "health": health,
        "changed": changed,
        "next_actions": [
            "Run lead_expander with the updated query bank.",
            "Let the main autopilot collect richer matches and outreach signals.",
            "Use reply-loop and control tower signals to decide the next self-dev iteration.",
        ],
    }

    _safe_write_json(PLAN_JSON, plan)
    _safe_write_csv(
        BACKLOG_CSV,
        ["rank", "area", "priority", "title", "action", "reason", "file_hint"],
        backlog,
    )
    _safe_write_text(BRIEF_MD, _render_brief(counts, health, added_buyers, added_suppliers))
    _safe_write_text(PATCH_PLAN_MD, _render_patch_plan(added_buyers, added_suppliers, severity))
    _safe_write_text(CHANGES_TXT, _render_changes(added_buyers, added_suppliers))

    print(
        f"[platform-self-dev] buyers_added={len(added_buyers)} suppliers_added={len(added_suppliers)} severity={severity}"
    )
    print(
        f"[platform-self-dev] wrote: {LEAD_QUERIES_FILE}, {PLAN_JSON}, {BACKLOG_CSV}, {BRIEF_MD}, {PATCH_PLAN_MD}, {CHANGES_TXT}"
    )


if __name__ == "__main__":
    main()
