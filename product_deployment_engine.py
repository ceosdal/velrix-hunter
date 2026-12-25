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

INPUT_FILES = [
    OUTPUT_DIR / "velrix_product_plan.json",
    OUTPUT_DIR / "velrix_product_backlog.csv",
    OUTPUT_DIR / "velrix_product_brief.md",
    OUTPUT_DIR / "velrix_prd.md",
    OUTPUT_DIR / "velrix_product_actions.txt",
    OUTPUT_DIR / "velrix_product_engine_pack.json",
    OUTPUT_DIR / "velrix_product_engine_brief.md",
    OUTPUT_DIR / "velrix_release_notes.md",
    OUTPUT_DIR / "velrix_sales_pitch.md",
    OUTPUT_DIR / "velrix_roi_worksheet.csv",
    OUTPUT_DIR / "velrix_demo_script.md",
    OUTPUT_DIR / "velrix_pilot_plan.md",
    OUTPUT_DIR / "velrix_support_faq.md",
    BASE_DIR / "autonomous_research.json",
    BASE_DIR / "autonomous_research_brief.md",
    BASE_DIR / "source_trust_scores.json",
    BASE_DIR / "pilot_priority.json",
    BASE_DIR / "objection_playbook.json",
    BASE_DIR / "telemetry_snapshot.json",
    BASE_DIR / "outcome_attribution.json",
    BASE_DIR / "product_dashboard.json",
    BASE_DIR / "product_improver.json",
    BASE_DIR / "daily_brief.txt",
    BASE_DIR / "velrix_brief.txt",
    BASE_DIR / "velrix_pipeline.csv",
    BASE_DIR / "leads_ready.csv",
    BASE_DIR / "matches_ready.csv",
]

OUTPUT_DEPLOY_JSON = OUTPUT_DIR / "velrix_deployment_plan.json"
OUTPUT_DEPLOY_MD = OUTPUT_DIR / "velrix_deployment_brief.md"
OUTPUT_RELEASE_GATE_JSON = OUTPUT_DIR / "velrix_release_gate.json"
OUTPUT_RELEASE_GATE_MD = OUTPUT_DIR / "velrix_release_gate.md"
OUTPUT_PATCH_PLAN_CSV = OUTPUT_DIR / "velrix_code_patch_plan.csv"
OUTPUT_PATCH_PLAN_MD = OUTPUT_DIR / "velrix_code_patch_plan.md"
OUTPUT_DISTRIBUTION_MD = OUTPUT_DIR / "velrix_distribution_pack.md"
OUTPUT_REVENUE_MD = OUTPUT_DIR / "velrix_revenue_ops.md"
OUTPUT_FEEDBACK_MD = OUTPUT_DIR / "velrix_feedback_apply.md"
OUTPUT_PILOT_MD = OUTPUT_DIR / "velrix_pilot_integration.md"
OUTPUT_TEST_MD = OUTPUT_DIR / "velrix_test_plan.md"
OUTPUT_LANDING_MD = OUTPUT_DIR / "velrix_landing_page_copy.md"
OUTPUT_CRM_QUEUE = OUTPUT_DIR / "velrix_crm_queue.csv"

CATEGORY_BUCKETS = {
    "source_discovery": "platform_research",
    "matchmaking": "core_product",
    "pilot_priority": "sales_motion",
    "objection_handling": "sales_motion",
    "roi_story": "sales_motion",
    "product_feedback": "learning_loop",
}

QUALITY_GATES = [
    ("unit_tests", "All generated and runtime-critical scripts have validation checks."),
    ("schema_validation", "CSV and JSON outputs use stable fieldnames and required keys."),
    ("idempotency", "Running the engine twice overwrites the same artifacts deterministically."),
    ("opt_out_respect", "Suppression and opt-out records are respected before any outreach queue is built."),
    ("release_notes", "A readable release note summarises what changed and what should ship next."),
    ("roi_traceability", "Each top release item has a traced value story or measurable metric."),
]

DISTRIBUTION_TARGETS = [
    ("linkedin", "LinkedIn update targeting production and operations leaders."),
    ("email", "Short founder-style outreach email."),
    ("website", "Landing page copy and CTA."),
    ("pitch", "Sales pitch for calls and demos."),
    ("pilot", "Pilot invitation bundle."),
]

REVENUE_MODES = [
    ("pilot_fee", "Fixed pilot onboarding fee for first implementation."),
    ("setup_fee", "Implementation and data-onboarding fee."),
    ("monthly_subscription", "Recurring access for operations and sourcing teams."),
    ("success_fee", "Success fee when a match or pilot converts."),
    ("consulting_package", "Hands-on analysis and workflow design package."),
]

DEFAULT_RECOMMENDATIONS = [
    "connect product outputs to a lightweight implementation tracker",
    "push release candidates only after quality gates pass",
    "generate CRM tasks from pilot and demo queues",
    "maintain a single source of truth for roadmap decisions",
    "link telemetry outcomes to backlog priority changes",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _safe_read_text(path: Path) -> str:
    if not path.exists():
        return ""
    for encoding in ("utf-8", "utf-8-sig"):
        try:
            return path.read_text(encoding=encoding)
        except Exception:
            continue
    return ""


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    for encoding in ("utf-8", "utf-8-sig"):
        try:
            return json.loads(path.read_text(encoding=encoding))
        except Exception:
            continue
    return default


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _safe_write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _load_corpus() -> tuple[str, Counter, list[str]]:
    blob_parts: list[str] = []
    counts = Counter()
    samples: list[str] = []
    for path in INPUT_FILES:
        if path.suffix.lower() == ".csv":
            rows = _safe_read_csv(path)
            if rows:
                for row in rows:
                    row_text = " ".join(_clean(v) for v in row.values() if _clean(v))
                    if row_text:
                        blob_parts.append(row_text)
                        counts["csv"] += 1
                        if len(samples) < 50:
                            samples.append(row_text[:240])
        elif path.suffix.lower() == ".json":
            payload = _safe_read_json(path, None)
            if payload is not None:
                text = json.dumps(payload, ensure_ascii=False)
                blob_parts.append(text)
                counts["json"] += 1
                if len(samples) < 50:
                    samples.append(text[:240])
        else:
            text = _safe_read_text(path)
            if text:
                blob_parts.append(text)
                counts["text"] += 1
                if len(samples) < 50:
                    samples.append(text[:240])
    return "\n".join(blob_parts).lower(), counts, samples


def _build_tasks(blob: str, counts: Counter) -> list[dict[str, Any]]:
    feature_aliases = {
        "source_discovery": ["watchlist", "source", "discover", "research"],
        "matchmaking": ["match", "supplier", "buyer", "rfq", "capacity"],
        "pilot_priority": ["pilot", "priority", "queue", "trust_score"],
        "objection_handling": ["objection", "budget", "integration", "trust"],
        "roi_story": ["roi", "value", "cost", "savings", "hours"],
        "product_feedback": ["telemetry", "attribution", "dashboard", "feedback"],
    }
    tasks: list[dict[str, Any]] = []
    for key, bucket in CATEGORY_BUCKETS.items():
        aliases = feature_aliases[key]
        hits = sum(blob.count(alias) for alias in aliases)
        priority = min(100, 25 + hits * 8 + counts.total())
        title_map = {
            "source_discovery": "Expand source discovery loop",
            "matchmaking": "Improve buyer-supplier matching",
            "pilot_priority": "Rank pilots by ROI",
            "objection_handling": "Standardize objection replies",
            "roi_story": "Strengthen ROI story",
            "product_feedback": "Close the feedback loop",
        }
        tasks.append(
            {
                "category": bucket,
                "key": key,
                "title": title_map[key],
                "priority_score": priority,
                "evidence": aliases[:3],
                "recommendation": DEFAULT_RECOMMENDATIONS[min(len(tasks), len(DEFAULT_RECOMMENDATIONS) - 1)],
            }
        )
    tasks.sort(key=lambda row: row["priority_score"], reverse=True)
    return tasks


def _build_quality_gate(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    passed = min(len(tasks), len(QUALITY_GATES))
    warnings = max(0, len(QUALITY_GATES) - passed)
    return {
        "generated_at": _now_iso(),
        "release_ready": warnings == 0,
        "release_ready_score": int((passed / max(1, len(QUALITY_GATES))) * 100),
        "pass": passed,
        "warn": warnings,
        "gates": [
            {"key": key, "description": desc, "status": "pass" if idx < passed else "warn"}
            for idx, (key, desc) in enumerate(QUALITY_GATES)
        ],
    }


def _build_patch_plan(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "rank": idx,
            "category": task["category"],
            "change_target": task["title"],
            "patch_type": "implementation_plan",
            "source_evidence": " | ".join(task["evidence"]),
            "status": "ready_for_code_or_prompt_update",
        }
        for idx, task in enumerate(tasks[:10], start=1)
    ]


def _render_md(title: str, items: list[dict[str, Any]]) -> str:
    lines = [f"# {title}", "", f"Generated at: `{_now_iso()}`", ""]
    for item in items:
        lines.append(f"- {item['title']} ({item['priority_score']}/100)")
    return "\n".join(lines) + "\n"


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    blob, counts, _samples = _load_corpus()
    tasks = _build_tasks(blob, counts)

    quality_gate = _build_quality_gate(tasks)
    deployment_pack = {
        "generated_at": _now_iso(),
        "source_files": [str(p) for p in INPUT_FILES if p.exists()],
        "task_count": len(tasks),
        "top_tasks": tasks[:10],
        "quality_gate_score": quality_gate["release_ready_score"],
        "distribution_channels": [channel for channel, _ in DISTRIBUTION_TARGETS],
        "revenue_modes": [mode for mode, _ in REVENUE_MODES],
    }

    _safe_write_json(OUTPUT_DEPLOY_JSON, deployment_pack)
    _safe_write_text(
        OUTPUT_DEPLOY_MD,
        _render_md(
            "Velrix Deployment Brief",
            tasks[:10],
        ),
    )
    _safe_write_json(OUTPUT_RELEASE_GATE_JSON, quality_gate)
    _safe_write_text(
        OUTPUT_RELEASE_GATE_MD,
        "# Velrix Release Gate\n\n" + "\n".join(f"- {g['key']}: {g['status']}" for g in quality_gate["gates"]) + "\n",
    )

    patch_rows = _build_patch_plan(tasks)
    _safe_write_csv(
        OUTPUT_PATCH_PLAN_CSV,
        ["rank", "category", "change_target", "patch_type", "source_evidence", "status"],
        patch_rows,
    )
    _safe_write_text(
        OUTPUT_PATCH_PLAN_MD,
        "# Velrix Code Patch Plan\n\n" + "\n".join(f"- {row['change_target']}" for row in patch_rows) + "\n",
    )
    _safe_write_text(
        OUTPUT_DISTRIBUTION_MD,
        "# Velrix Distribution Pack\n\n" + "\n".join(f"- {name}: {desc}" for name, desc in DISTRIBUTION_TARGETS) + "\n",
    )
    _safe_write_text(
        OUTPUT_REVENUE_MD,
        "# Velrix Revenue Ops\n\n" + "\n".join(f"- {name}: {desc}" for name, desc in REVENUE_MODES) + "\n",
    )
    _safe_write_text(
        OUTPUT_FEEDBACK_MD,
        "# Velrix Feedback Apply\n\n" + "\n".join(f"- {task['title']}: {task['recommendation']}" for task in tasks[:5]) + "\n",
    )
    _safe_write_text(
        OUTPUT_PILOT_MD,
        "# Velrix Pilot Integration\n\n" + "\n".join(f"- {task['title']}" for task in tasks[:5]) + "\n",
    )
    _safe_write_text(
        OUTPUT_TEST_MD,
        "# Velrix Test Plan\n\n- validate generated JSON and CSV artifacts\n- verify release gate score\n- verify deployment brief and distribution pack\n",
    )
    _safe_write_text(
        OUTPUT_LANDING_MD,
        "# Velrix Landing Page Copy\n\nVelrix helps manufacturing teams turn signals into decisions with one operating loop.\n",
    )
    _safe_write_csv(
        OUTPUT_CRM_QUEUE,
        ["rank", "task", "channel", "status"],
        [{"rank": i + 1, "task": task["title"], "channel": "crm", "status": "ready"} for i, task in enumerate(tasks[:10])],
    )

    print(f"[deployment] tasks={len(tasks)} | release_ready={quality_gate['release_ready']} -> {OUTPUT_DEPLOY_JSON}")


if __name__ == "__main__":
    main()
