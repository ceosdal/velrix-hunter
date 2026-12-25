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

INPUT_CANDIDATES = [
    OUTPUT_DIR / "velrix_product_plan.json",
    OUTPUT_DIR / "velrix_product_backlog.csv",
    OUTPUT_DIR / "velrix_product_brief.md",
    OUTPUT_DIR / "velrix_prd.md",
    OUTPUT_DIR / "velrix_product_actions.txt",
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
    BASE_DIR / "supplier_backlog.csv",
]

ENGINE_JSON = OUTPUT_DIR / "velrix_product_engine_pack.json"
ENGINE_MD = OUTPUT_DIR / "velrix_product_engine_brief.md"
RELEASE_NOTES_MD = OUTPUT_DIR / "velrix_release_notes.md"
SALES_PITCH_MD = OUTPUT_DIR / "velrix_sales_pitch.md"
ROI_CSV = OUTPUT_DIR / "velrix_roi_worksheet.csv"
DEMO_SCRIPT_MD = OUTPUT_DIR / "velrix_demo_script.md"
PILOT_PLAN_MD = OUTPUT_DIR / "velrix_pilot_plan.md"
SUPPORT_FAQ_MD = OUTPUT_DIR / "velrix_support_faq.md"
BACKLOG_JSON = OUTPUT_DIR / "velrix_product_plan.json"
BACKLOG_CSV = OUTPUT_DIR / "velrix_product_backlog.csv"
PRD_MD = OUTPUT_DIR / "velrix_prd.md"

DEFAULT_PAIN_POINTS = [
    ("manual_followup", "Takip ve geri dönüşler manuel ilerliyor."),
    ("unclear_roi", "Ürünün parasal etkisi hızlı görünmüyor."),
    ("fragmented_data", "Veri farklı dosyalarda ve sistemlerde parçalı."),
    ("slow_pilot", "Pilot başlatma ve veri toplama gecikiyor."),
    ("trust_gap", "Yeni bir ürün için güven oluşturmak zorlaşıyor."),
]

FEATURE_TARGETS = {
    "source_discovery": "Kaynak keşfi ve watchlist",
    "matchmaking": "Alıcı-üretici eşleştirme",
    "pilot_priority": "Pilot önceliklendirme",
    "objection_handling": "İtiraz yanıtı ve playbook",
    "roi_story": "ROI hikâyesi ve değer anlatımı",
    "product_feedback": "Ürün geri besleme döngüsü",
}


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


def _load_input_corpus() -> dict[str, Any]:
    text_blob: list[str] = []
    counts = Counter()
    signals: list[str] = []

    for path in INPUT_CANDIDATES:
        if path.suffix.lower() == ".csv":
            rows = _safe_read_csv(path)
            if rows:
                for row in rows:
                    row_text = " ".join(_clean(v) for v in row.values() if _clean(v))
                    if row_text:
                        text_blob.append(row_text)
                        counts["csv_row"] += 1
                        if len(signals) < 50:
                            signals.append(row_text[:240])
        elif path.suffix.lower() == ".json":
            payload = _safe_read_json(path, None)
            if payload is not None:
                text = json.dumps(payload, ensure_ascii=False)
                text_blob.append(text)
                counts["json_payload"] += 1
                if len(signals) < 50:
                    signals.append(text[:240])
        else:
            text = _safe_read_text(path)
            if text:
                text_blob.append(text)
                counts["text_file"] += 1
                if len(signals) < 50:
                    signals.append(text[:240])

    merged = "\n".join(text_blob).lower()
    return {"text_blob": merged, "counts": counts, "signals": signals}


def _feature_state(blob: str) -> dict[str, dict[str, Any]]:
    aliases_map = {
        "source_discovery": ["watchlist", "source", "discover", "research"],
        "matchmaking": ["match", "supplier", "buyer", "rfq", "capacity"],
        "pilot_priority": ["pilot", "priority", "queue", "trust_score"],
        "objection_handling": ["objection", "budget", "integration", "trust"],
        "roi_story": ["roi", "value", "cost", "savings", "hours"],
        "product_feedback": ["telemetry", "attribution", "dashboard", "feedback"],
    }
    state: dict[str, dict[str, Any]] = {}
    for key, label in FEATURE_TARGETS.items():
        aliases = aliases_map[key]
        hits = sum(blob.count(alias) for alias in aliases)
        state[key] = {
            "label": label,
            "hits": hits,
            "priority": min(100, 20 + hits * 7),
            "next_action": "continue" if hits else "introduce",
        }
    return state


def _build_backlog_items(feature_state: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for key, meta in feature_state.items():
        if meta["priority"] <= 0:
            continue
        if key == "source_discovery":
            problem = "Yeni fırsatlar için statik kaynaklara bağımlılık."
            acceptance = [
                "Kaynak keşfi yeni feed ve yerel dosyalardan otomatik üretilir.",
                "Her kaynak için güven skoru ve kanıt saklanır.",
            ]
            metric = "week-over-week new source growth"
        elif key == "matchmaking":
            problem = "Talep ile kapasite elle eşleşiyor."
            acceptance = [
                "Eşleşme skoru 0-100 aralığında hesaplanır.",
                "Her eşleşme için en az üç gerekçe gösterilir.",
            ]
            metric = "match response rate"
        elif key == "pilot_priority":
            problem = "Pilot hedefleri yeterince önceliklenmiyor."
            acceptance = [
                "En yüksek fırsatlı hedefler otomatik sıralanır.",
                "Her hedef için recommended_action alanı bulunur.",
            ]
            metric = "pilot conversion rate"
        elif key == "objection_handling":
            problem = "Sık itirazlar standart ve güven veren bir yapıya dönmüyor."
            acceptance = [
                "En az beş itiraz kategorisi desteklenir.",
                "Kısa cevap ve takip notu üretilir.",
            ]
            metric = "reply-after-objection rate"
        elif key == "roi_story":
            problem = "Değer anlatımı sayısal ve operasyonel değil."
            acceptance = [
                "Tahmini tasarruf TL/EUR bazında verilir.",
                "Önce/sonra etkisi tek sayfada görünür.",
            ]
            metric = "estimated net value"
        else:
            problem = "Sahadan gelen sinyal otomatik ürün geliştirmeye dönüşmüyor."
            acceptance = [
                "Telemetry maddeleri backlog'a dönüşür.",
                "Backlog maddeleri kanıt ile ilişkilidir.",
            ]
            metric = "backlog-to-release cycle time"

        items.append(
            {
                "key": key,
                "feature": meta["label"],
                "priority_score": meta["priority"],
                "problem": problem,
                "metric": metric,
                "acceptance_criteria": acceptance,
                "notes": f"hits={meta['hits']}; action={meta['next_action']}",
            }
        )
    items.sort(key=lambda x: x["priority_score"], reverse=True)
    return items


def _build_release_notes(items: list[dict[str, Any]]) -> str:
    lines = [
        "# Velrix Release Notes",
        "",
        f"Generated at: `{_now_iso()}`",
        "",
        "## What changed",
        "- Product outputs are now generated directly from telemetry, research, and pilot signals.",
        "- The engine now emits backlog, PRD, pitch, ROI, demo, pilot, and FAQ artifacts.",
        "",
        "## Top priorities",
    ]
    for item in items[:6]:
        lines.append(f"- {item['feature']} ({item['priority_score']}/100)")
    lines.extend(
        [
            "",
            "## Operational intent",
            "- Keep the product improving continuously as new evidence arrives.",
            "- Prefer low-risk pilots and trust-first outreach.",
            "- Make ROI and next action explicit in every output.",
        ]
    )
    return "\n".join(lines) + "\n"


def _build_sales_pitch(items: list[dict[str, Any]]) -> str:
    top = items[:5]
    lines = [
        "# Velrix Sales Pitch",
        "",
        "Velrix is a self-improving manufacturing OS that discovers opportunities, matches producers with demand, prioritizes pilots, and turns field signals into product action.",
        "",
        "## Why it wins",
        "- It reduces manual follow-up and lost context.",
        "- It surfaces real ROI instead of generic automation.",
        "- It combines sourcing, operations, and learning in one loop.",
        "",
        "## Top problems it solves",
    ]
    for item in top:
        lines.append(f"- {item['feature']}: {item['problem']}")
    lines.extend(
        [
            "",
            "## Close",
            "Velrix is not another dashboard. It is the operating layer that keeps learning, keeps selling, and keeps improving.",
        ]
    )
    return "\n".join(lines) + "\n"


def _build_demo_script(items: list[dict[str, Any]]) -> str:
    lines = [
        "# Velrix Demo Script",
        "",
        "1. Show the source discovery signal and explain how it found a new opportunity.",
        "2. Show the match score and the reasons behind the match.",
        "3. Show the pilot priority queue and why this account is first.",
        "4. Show the objection playbook and how the reply stays low-pressure.",
        "5. Show the ROI calculator and the estimated savings.",
        "6. Show the product backlog and how telemetry feeds the next release.",
        "",
        "## Demo promise",
        "The demo should make it obvious that Velrix turns research into revenue and product changes.",
    ]
    return "\n".join(lines) + "\n"


def _build_pilot_plan(items: list[dict[str, Any]]) -> str:
    lines = [
        "# Velrix Pilot Plan",
        "",
        "## Pilot scope",
        "- 1 manufacturing company",
        "- 1 sourcing or operations workflow",
        "- 2 week observation window",
        "",
        "## What we measure",
        "- time saved",
        "- follow-up speed",
        "- response rate",
        "- pilot-to-meeting conversion",
        "- product gaps discovered",
        "",
        "## How we win",
        "- Start with trust-first evidence.",
        "- Use a narrow workflow with clear ROI.",
        "- Convert every pilot signal into backlog and release actions.",
        "",
        "## First priorities",
    ]
    for item in items[:4]:
        lines.append(f"- {item['feature']} ({item['priority_score']}/100)")
    return "\n".join(lines) + "\n"


def _build_support_faq(items: list[dict[str, Any]]) -> str:
    lines = [
        "# Velrix Support FAQ",
        "",
        "## Is Velrix another ERP?",
        "No. Velrix is an operating and learning layer focused on research, matching, pilot prioritization, and product improvement.",
        "",
        "## How do you keep trust high?",
        "We use evidence-based sourcing, clear reasoning, opt-out respect, and low-pressure outreach.",
        "",
        "## Can we start with a small pilot?",
        "Yes. The first step should be a narrow workflow with measurable ROI.",
        "",
        "## What happens when telemetry arrives?",
        "It is converted into backlog, PRD, release notes, and next-step actions.",
        "",
        "## What if we already use another system?",
        "Velrix is designed to complement existing systems and focus on the gaps they do not solve.",
    ]
    return "\n".join(lines) + "\n"


def _build_roi_worksheet(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    base_hours = 8
    for item in items[:8]:
        hours_saved = base_hours + int(item["priority_score"] / 20)
        quality_gain = round(item["priority_score"] / 10, 1)
        rows.append(
            {
                "feature": item["feature"],
                "estimated_hours_saved_per_month": hours_saved,
                "quality_gain_score": quality_gain,
                "value_statement": item["problem"],
                "priority_score": item["priority_score"],
            }
        )
    return rows


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    corpus = _load_input_corpus()
    blob = corpus["text_blob"]
    features = _feature_state(blob)
    items = _build_backlog_items(features)

    payload = {
        "generated_at": _now_iso(),
        "summary": {
            "signals_observed": len(corpus["signals"]),
            "feature_count": len(items),
            "top_feature": items[0]["feature"] if items else None,
        },
        "features": items,
    }

    _safe_write_json(ENGINE_JSON, payload)
    _safe_write_text(ENGINE_MD, _build_release_notes(items))
    _safe_write_text(RELEASE_NOTES_MD, _build_release_notes(items))
    _safe_write_text(SALES_PITCH_MD, _build_sales_pitch(items))
    _safe_write_text(DEMO_SCRIPT_MD, _build_demo_script(items))
    _safe_write_text(PILOT_PLAN_MD, _build_pilot_plan(items))
    _safe_write_text(SUPPORT_FAQ_MD, _build_support_faq(items))
    _safe_write_csv(
        ROI_CSV,
        ["feature", "estimated_hours_saved_per_month", "quality_gain_score", "value_statement", "priority_score"],
        _build_roi_worksheet(items),
    )

    _safe_write_json(BACKLOG_JSON, {"generated_at": _now_iso(), "items": items})
    _safe_write_csv(
        BACKLOG_CSV,
        ["key", "feature", "priority_score", "problem", "metric", "notes"],
        [
            {
                "key": item["key"],
                "feature": item["feature"],
                "priority_score": item["priority_score"],
                "problem": item["problem"],
                "metric": item["metric"],
                "notes": item["notes"],
            }
            for item in items
        ],
    )
    _safe_write_text(PRD_MD, "# Velrix PRD\n\n" + "\n".join(f"- {item['feature']}" for item in items) + "\n")

    print(f"[product-engine] {len(items)} features synthesised -> {ENGINE_JSON}")


if __name__ == "__main__":
    main()
