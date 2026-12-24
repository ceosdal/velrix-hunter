from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path('.')
OUTPUT_DIR = BASE_DIR / 'product_outputs'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INPUT_FILES = [
    OUTPUT_DIR / 'velrix_action_queue.csv',
    OUTPUT_DIR / 'velrix_crm_tasks.csv',
    OUTPUT_DIR / 'velrix_autosend_log.csv',
    OUTPUT_DIR / 'velrix_reply_loop_updates.csv',
    OUTPUT_DIR / 'velrix_reply_loop_crm.csv',
    OUTPUT_DIR / 'velrix_reply_loop_followups.csv',
    OUTPUT_DIR / 'velrix_reply_loop_hot_leads.csv',
    BASE_DIR / 'matches_ready.csv',
    BASE_DIR / 'leads_ready.csv',
]

OUTPUT_JSON = OUTPUT_DIR / 'velrix_account_memory.json'
OUTPUT_CSV = OUTPUT_DIR / 'velrix_account_memory.csv'
OUTPUT_MD = OUTPUT_DIR / 'velrix_account_memory.md'


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(value: Any) -> str:
    return re.sub(r'\s+', ' ', str(value or '')).strip()


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open('r', encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        try:
            return json.loads(path.read_text(encoding='utf-8-sig'))
        except Exception:
            return default


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _safe_write_md(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def _company_key(row: dict[str, str]) -> str:
    for key in ('company', 'buyer_company', 'account', 'company_name', 'name'):
        value = _clean(row.get(key, ''))
        if value:
            return value
    email = _clean(row.get('email', row.get('buyer_email', ''))).lower()
    if email:
        return email.split('@', 1)[-1]
    domain = _clean(row.get('domain', row.get('buyer_domain', ''))).lower()
    if domain:
        return domain
    return 'Unknown Company'


def _extract_source_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for path in INPUT_FILES:
        rows.extend(_safe_read_csv(path))
    return rows


def _aggregate(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    bucket: dict[str, dict[str, Any]] = defaultdict(lambda: {
        'company': '',
        'email': '',
        'country': '',
        'domain': '',
        'last_action_type': '',
        'last_subject': '',
        'last_status': '',
        'last_due_at': '',
        'last_note': '',
        'priority_score': 0.0,
        'touches': 0,
        'sent_count': 0,
        'reply_count': 0,
        'hot_count': 0,
        'opt_out_count': 0,
        'bounce_count': 0,
        'actions': set(),
    })

    for row in rows:
        company = _company_key(row)
        item = bucket[company]
        item['company'] = company
        item['email'] = item['email'] or _clean(row.get('email', row.get('buyer_email', '')))
        item['country'] = item['country'] or _clean(row.get('country', row.get('buyer_country', '')))
        item['domain'] = item['domain'] or _clean(row.get('domain', row.get('buyer_domain', '')))
        item['last_action_type'] = _clean(row.get('action_type', row.get('task_type', item['last_action_type']))) or item['last_action_type']
        item['last_subject'] = _clean(row.get('subject', item['last_subject'])) or item['last_subject']
        item['last_status'] = _clean(row.get('status', row.get('send_status', row.get('reply_status', item['last_status'])))) or item['last_status']
        item['last_due_at'] = _clean(row.get('due_at', item['last_due_at'])) or item['last_due_at']
        item['last_note'] = _clean(row.get('notes', row.get('body_hint', row.get('reason', item['last_note'])))) or item['last_note']
        try:
            item['priority_score'] = max(item['priority_score'], float(row.get('priority_score', 0) or 0))
        except ValueError:
            pass
        item['touches'] += 1
        if _clean(row.get('send_status', '')).upper() == 'SENT':
            item['sent_count'] += 1
        if _clean(row.get('reply_status', '')).upper() in {'REPLIED', 'RFQ_HOT'}:
            item['reply_count'] += 1
        if _clean(row.get('reply_status', '')).upper() == 'RFQ_HOT':
            item['hot_count'] += 1
        if _clean(row.get('reply_status', '')).upper() == 'OPT_OUT':
            item['opt_out_count'] += 1
        if _clean(row.get('reply_status', '')).upper() == 'BOUNCED':
            item['bounce_count'] += 1
        act = _clean(row.get('action_type', row.get('task_type', '')))
        if act:
            item['actions'].add(act)

    memory: list[dict[str, Any]] = []
    for company, item in bucket.items():
        next_action = 'send_intro'
        if item['opt_out_count'] > 0:
            next_action = 'suppress'
        elif item['bounce_count'] > 0:
            next_action = 'verify_email'
        elif item['hot_count'] > 0:
            next_action = 'schedule_meeting'
        elif item['reply_count'] > 0:
            next_action = 'prepare_proposal'
        elif item['sent_count'] > 0:
            next_action = 'follow_up'

        summary = f"{company}: {item['touches']} touches, {item['sent_count']} sends, {item['reply_count']} replies"
        memory.append({
            'company': company,
            'email': item['email'],
            'country': item['country'],
            'domain': item['domain'],
            'priority_score': round(item['priority_score'], 2),
            'touches': item['touches'],
            'sent_count': item['sent_count'],
            'reply_count': item['reply_count'],
            'hot_count': item['hot_count'],
            'opt_out_count': item['opt_out_count'],
            'bounce_count': item['bounce_count'],
            'last_action_type': item['last_action_type'],
            'last_subject': item['last_subject'],
            'last_status': item['last_status'],
            'last_due_at': item['last_due_at'],
            'last_note': item['last_note'],
            'next_action': next_action,
            'account_summary': summary,
            'actions_seen': ' | '.join(sorted(item['actions'])) if item['actions'] else '',
        })
    memory.sort(key=lambda r: (r['priority_score'], r['touches']), reverse=True)
    return memory


def main() -> None:
    rows = _extract_source_rows()
    memory = _aggregate(rows)

    payload = {
        'generated_at': _now_iso(),
        'account_total': len(memory),
        'top_accounts': memory[:50],
    }
    _safe_write_json(OUTPUT_JSON, payload)
    _safe_write_csv(
        OUTPUT_CSV,
        ['company', 'email', 'country', 'domain', 'priority_score', 'touches', 'sent_count', 'reply_count', 'hot_count', 'opt_out_count', 'bounce_count', 'last_action_type', 'last_subject', 'last_status', 'last_due_at', 'last_note', 'next_action', 'account_summary', 'actions_seen'],
        memory,
    )

    md_lines = [
        '# Velrix Account Memory',
        '',
        f'Generated at: `{payload["generated_at"]}`',
        '',
        '| Company | Next action | Priority | Touches | Replies |',
        '|---|---|---:|---:|---:|',
    ]
    for row in memory[:20]:
        md_lines.append(f"| {row['company']} | {row['next_action']} | {row['priority_score']} | {row['touches']} | {row['reply_count']} |")
    _safe_write_md(OUTPUT_MD, '\n'.join(md_lines) + '\n')
    print(f"[memory] {len(memory)} accounts tracked -> {OUTPUT_JSON}")


if __name__ == '__main__':
    main()
