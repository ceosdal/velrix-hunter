from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path('.')
OUTPUT_DIR = BASE_DIR / 'product_outputs'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INPUT_TEXTS = [
    OUTPUT_DIR / 'velrix_reply_loop_brief.md',
    OUTPUT_DIR / 'velrix_autosend_brief.md',
    OUTPUT_DIR / 'velrix_action_engine_brief.md',
    OUTPUT_DIR / 'velrix_account_memory.md',
    OUTPUT_DIR / 'velrix_account_memory.csv',
    OUTPUT_DIR / 'velrix_reply_loop_updates.csv',
    OUTPUT_DIR / 'velrix_reply_loop_queue.csv',
    OUTPUT_DIR / 'velrix_reply_loop_hot_leads.csv',
    OUTPUT_DIR / 'velrix_reply_loop_bounces.csv',
    OUTPUT_DIR / 'velrix_reply_loop_crm.csv',
    BASE_DIR / 'matches_ready.csv',
    BASE_DIR / 'leads_ready.csv',
]

OUTPUT_JSON = OUTPUT_DIR / 'velrix_objection_learning.json'
OUTPUT_MD = OUTPUT_DIR / 'velrix_objection_learning.md'
OUTPUT_CSV = OUTPUT_DIR / 'velrix_objection_learning.csv'

PATTERNS = {
    'budget': ('budget', 'price', 'cost', 'expensive', 'too much', 'roi', 'investment', 'fee'),
    'timing': ('later', 'not now', 'busy', 'next quarter', 'this quarter', 'no time', 'follow up'),
    'trust': ('trust', 'spam', 'reliable', 'security', 'privacy', 'kvkk', 'gdpr', 'nda', 'nnda', 'ncnda'),
    'integration': ('integration', 'api', 'erp', 'migrate', 'sync', 'csv', 'export', 'import'),
    'already_has_tool': ('already use', 'we use', 'existing', 'sap', 'odoo', 'dynamics', 'another software'),
    'request_info': ('send info', 'details', 'pdf', 'deck', 'brochure', 'pricing', 'more information'),
    'opt_out': ('unsubscribe', 'opt out', 'remove me', 'do not contact', 'stop emailing', 'not interested'),
    'hot_rfq': ('rfq', 'quote', 'drawing', 'bom', 'lead time', 'capacity', 'pricing', 'part number'),
}

ACTION_BY_CATEGORY = {
    'budget': 'Lead with ROI, small pilot, and concrete savings.',
    'timing': 'Offer a low-risk short pilot and a later follow-up date.',
    'trust': 'Use a short trust-first intro, clear identity, and opt-out note.',
    'integration': 'Start from CSV/sample data before deeper integration talk.',
    'already_has_tool': 'Position Velrix as a gap-filler, not a replacement.',
    'request_info': 'Send a one-page summary and one clear CTA.',
    'opt_out': 'Suppress immediately and stop outreach.',
    'hot_rfq': 'Escalate to meeting and proposal fast track.',
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(value: Any) -> str:
    return re.sub(r'\s+', ' ', str(value or '')).strip().lower()


def _safe_read_text(path: Path) -> str:
    if not path.exists():
        return ''
    try:
        return path.read_text(encoding='utf-8')
    except Exception:
        try:
            return path.read_text(encoding='utf-8-sig')
        except Exception:
            return ''


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open('r', encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _safe_write_md(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def _collect_texts() -> list[str]:
    texts: list[str] = []
    for path in INPUT_TEXTS:
        if path.suffix.lower() == '.csv':
            rows = _safe_read_csv(path)
            for row in rows:
                texts.append(' '.join(_clean(v) for v in row.values() if _clean(v)))
        else:
            text = _safe_read_text(path)
            if text:
                texts.append(text)
    return texts


def _score_categories(texts: list[str]) -> list[dict[str, Any]]:
    counts = Counter()
    samples: dict[str, list[str]] = defaultdict(list)
    for text in texts:
        lower = _clean(text)
        if not lower:
            continue
        for category, words in PATTERNS.items():
            if any(word in lower for word in words):
                counts[category] += 1
                if len(samples[category]) < 3:
                    snippet = re.sub(r'\s+', ' ', text)[:180]
                    samples[category].append(snippet)

    rows: list[dict[str, Any]] = []
    for category, count in counts.items():
        rows.append({
            'category': category,
            'hit_count': count,
            'recommended_action': ACTION_BY_CATEGORY.get(category, 'Refine the message and follow up.'),
            'samples': ' | '.join(samples.get(category, [])),
        })
    rows.sort(key=lambda r: r['hit_count'], reverse=True)
    return rows


def main() -> None:
    texts = _collect_texts()
    rows = _score_categories(texts)

    playbook = {
        'generated_at': _now_iso(),
        'text_source_count': len(texts),
        'top_objections': rows[:20],
    }
    _safe_write_json(OUTPUT_JSON, playbook)
    _safe_write_csv(OUTPUT_CSV, ['category', 'hit_count', 'recommended_action', 'samples'], rows)

    md_lines = [
        '# Velrix Objection Learning',
        '',
        f'Generated at: `{playbook["generated_at"]}`',
        '',
        '| Category | Hits | Recommended action |',
        '|---|---:|---|',
    ]
    for row in rows[:20]:
        md_lines.append(f"| {row['category']} | {row['hit_count']} | {row['recommended_action']} |")
    _safe_write_md(OUTPUT_MD, '\n'.join(md_lines) + '\n')
    print(f"[objection] {len(rows)} categories learned -> {OUTPUT_JSON}")


if __name__ == '__main__':
    main()
