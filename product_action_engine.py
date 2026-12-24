from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path('.')
OUTPUT_DIR = BASE_DIR / 'product_outputs'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

INPUT_JSONS = [
    OUTPUT_DIR / 'velrix_product_engine_pack.json',
    OUTPUT_DIR / 'velrix_product_plan.json',
    OUTPUT_DIR / 'velrix_deployment_plan.json',
    BASE_DIR / 'pilot_priority.json',
    BASE_DIR / 'objection_playbook.json',
    BASE_DIR / 'source_trust_scores.json',
    BASE_DIR / 'product_dashboard.json',
    BASE_DIR / 'telemetry_snapshot.json',
    BASE_DIR / 'outcome_attribution.json',
]

INPUT_CSVS = [
    OUTPUT_DIR / 'velrix_product_backlog.csv',
    OUTPUT_DIR / 'velrix_product_engine_pack.csv',
    OUTPUT_DIR / 'velrix_code_patch_plan.csv',
    OUTPUT_DIR / 'velrix_crm_queue.csv',
    BASE_DIR / 'pilot_priority_queue.csv',
    BASE_DIR / 'matches_ready.csv',
    BASE_DIR / 'leads_ready.csv',
]

OUTPUT_ACTION_PACK = OUTPUT_DIR / 'velrix_action_engine_pack.json'
OUTPUT_ACTION_BRIEF = OUTPUT_DIR / 'velrix_action_engine_brief.md'
OUTPUT_ACTION_QUEUE = OUTPUT_DIR / 'velrix_action_queue.csv'
OUTPUT_CRM_TASKS = OUTPUT_DIR / 'velrix_crm_tasks.csv'
OUTPUT_FOLLOWUP_QUEUE = OUTPUT_DIR / 'velrix_followup_calendar.csv'
OUTPUT_PROPOSAL_PACK = OUTPUT_DIR / 'velrix_proposal_pack.md'
OUTPUT_MEETING_PACK = OUTPUT_DIR / 'velrix_meeting_pack.md'
OUTPUT_PAYMENT_PACK = OUTPUT_DIR / 'velrix_payment_reminder_pack.md'
OUTPUT_ACCOUNT_PLAN = OUTPUT_DIR / 'velrix_account_plan.md'
OUTPUT_NEXT_ACTIONS = OUTPUT_DIR / 'velrix_next_actions.txt'

ACTION_TYPES = [
    'crm_task',
    'followup',
    'proposal',
    'meeting',
    'payment_reminder',
]

FOLLOWUP_DELAYS = {
    'crm_task': 0,
    'meeting': 1,
    'proposal': 2,
    'followup': 3,
    'payment_reminder': 30,
}

DEFAULT_ACTIONS = [
    'Create CRM record and assign owner',
    'Send personalized intro email',
    'Schedule first follow-up',
    'Prepare proposal / pilot packet',
    'Prepare meeting briefing pack',
]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _clean(value: Any) -> str:
    return re.sub(r'\s+', ' ', str(value or '')).strip()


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


def _flatten(value: Any) -> str:
    if isinstance(value, dict):
        pieces = []
        for k, v in value.items():
            if k in {'title', 'feature', 'company', 'email', 'subject', 'body', 'recommended_action', 'problem', 'solution', 'metric'}:
                pieces.append(_clean(v))
            pieces.append(_flatten(v))
        return ' '.join(p for p in pieces if p)
    if isinstance(value, list):
        return ' '.join(_flatten(v) for v in value if _flatten(v))
    return _clean(value)


def _load_named_json(path: Path) -> dict[str, Any]:
    payload = _safe_read_json(path, {})
    if isinstance(payload, dict):
        return payload
    return {}


def _extract_targets() -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = []

    pilot_payload = _load_named_json(BASE_DIR / 'pilot_priority.json')
    for row in pilot_payload.get('targets', []):
        targets.append({
            'company': _clean(row.get('company', '')) or 'Unknown Company',
            'email': _clean(row.get('email', '')),
            'country': _clean(row.get('country', '')) or 'Unknown',
            'domain': _clean(row.get('domain', '')),
            'priority_score': float(row.get('priority_score', 0) or 0),
            'match_score': float(row.get('match_score', 0) or 0),
            'trust_score': float(row.get('trust_score', 0) or 0),
            'recommended_action': _clean(row.get('recommended_action', '')) or 'crm_task',
            'reason': _clean(row.get('reason', '')),
            'source_url': _clean(row.get('source_url', '')),
        })

    if not targets:
        for row in _safe_read_csv(BASE_DIR / 'matches_ready.csv'):
            email = _clean(row.get('buyer_email', '')).lower()
            if not email:
                continue
            targets.append({
                'company': _clean(row.get('buyer_company', row.get('company', 'Unknown Company'))),
                'email': email,
                'country': _clean(row.get('buyer_country', row.get('country', 'Unknown'))),
                'domain': _clean(row.get('domain', '')),
                'priority_score': float(row.get('match_score', 0) or 0),
                'match_score': float(row.get('match_score', 0) or 0),
                'trust_score': 50.0,
                'recommended_action': 'crm_task',
                'reason': _clean(row.get('match_reasons', row.get('reason', ''))),
                'source_url': _clean(row.get('source_url', '')),
            })

    seen = set()
    unique: list[dict[str, Any]] = []
    for row in sorted(targets, key=lambda x: (x['priority_score'], x['match_score']), reverse=True):
        key = row['email'] or row['company']
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)

    return unique[:20]


def _extract_product_signals() -> list[dict[str, Any]]:
    signals: list[dict[str, Any]] = []
    for path in INPUT_JSONS:
        payload = _safe_read_json(path, None)
        if payload is None:
            continue
        flat = _flatten(payload)
        if not flat:
            continue
        signals.append({'source': path.name, 'text': flat})

    for path in INPUT_CSVS:
        rows = _safe_read_csv(path)
        for row in rows:
            flat = ' '.join(_clean(v) for v in row.values() if _clean(v))
            if flat:
                signals.append({'source': path.name, 'text': flat})

    return signals


def _derive_priorities(signals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    token_counts = Counter()
    for signal in signals:
        for tok in re.split(r'[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]+', signal['text'].lower()):
            if len(tok) >= 4:
                token_counts[tok] += 1

    buckets = [
        ('crm_task', 'CRM hygiene', 'Open or update the account record, log context, and assign follow-up owner.'),
        ('followup', 'Follow-up cadence', 'Schedule the next touchpoint and set a concrete reminder.'),
        ('proposal', 'Proposal pack', 'Prepare a short proposal or pilot packet.'),
        ('meeting', 'Meeting pack', 'Prepare a meeting brief and agenda.'),
        ('payment_reminder', 'Payment readiness', 'Prepare payment follow-up wording and invoice readiness.'),
    ]

    priority_map: dict[str, int] = {}
    for action_type, _, _ in buckets:
        if action_type == 'crm_task':
            score = token_counts.get('lead', 0) + token_counts.get('crm', 0) + token_counts.get('contact', 0) + 25
        elif action_type == 'followup':
            score = token_counts.get('followup', 0) + token_counts.get('reply', 0) + token_counts.get('open', 0) + 20
        elif action_type == 'proposal':
            score = token_counts.get('proposal', 0) + token_counts.get('pilot', 0) + token_counts.get('roi', 0) + 18
        elif action_type == 'meeting':
            score = token_counts.get('meeting', 0) + token_counts.get('calendar', 0) + token_counts.get('demo', 0) + 16
        else:
            score = token_counts.get('payment', 0) + token_counts.get('invoice', 0) + token_counts.get('billing', 0) + 8
        priority_map[action_type] = min(score, 100)

    ordered = sorted(buckets, key=lambda item: priority_map[item[0]], reverse=True)
    return [
        {
            'action_type': action_type,
            'label': label,
            'description': description,
            'priority_score': priority_map[action_type],
        }
        for action_type, label, description in ordered
    ]


def _compose_subject(target: dict[str, Any], action_type: str) -> str:
    company = target['company']
    if action_type == 'crm_task':
        return f'CRM kaydı aç | {company}'
    if action_type == 'followup':
        return f'Nazik takip | {company}'
    if action_type == 'proposal':
        return f'Teklif / pilot paketi | {company}'
    if action_type == 'meeting':
        return f'Kısa görüşme notu | {company}'
    return f'Ödeme / fatura hazırlığı | {company}'


def _compose_body(target: dict[str, Any], action_type: str) -> str:
    company = target['company']
    reason = target.get('reason', '') or 'veri ve akış sinyalleri'
    if action_type == 'crm_task':
        return (
            f"{company} için CRM kaydı aç.\n"
            f"İletişim: {target.get('email') or 'TBD'}\n"
            f"Ülke: {target.get('country')}\n"
            f"Skor: {target.get('priority_score')}\n"
            f"Neden: {reason}\n"
            f"İşlem: kişiselleştirilmiş ilk temas gönderildiğinde notları buraya bağla."
        )
    if action_type == 'followup':
        return (
            f"{company} için 3 günlük takip hazırla.\n"
            f"Önceki temasın nedeni: {reason}\n"
            f"Ton: kısa, güven veren, baskısız.\n"
            f"Amaç: yanıt almak veya doğru karar vericiye ulaşmak."
        )
    if action_type == 'proposal':
        return (
            f"{company} için 1 sayfalık teklif / pilot paketi hazırla.\n"
            f"Bölümler: problem, çözüm, beklenen fayda, pilot kapsamı, next step.\n"
            f"Kanıt: {reason}\n"
            f"Amaç: hızlı karar ve kısa pilot başlangıcı."
        )
    if action_type == 'meeting':
        return (
            f"{company} için görüşme dosyası hazırla.\n"
            f"Agenda: 1) sorun 2) veri ihtiyacı 3) pilot 4) karar 5) sonraki adım.\n"
            f"Konuşma notu: güven veren, net, kısa.\n"
            f"Neden şimdi: {reason}."
        )
    return (
        f"{company} için ödeme / fatura hatırlatma paketi hazırla.\n"
        f"Bu paket, anlaşma sonrası ödeme akışını kolaylaştırmak için kullanılacak.\n"
        f"Ton: resmi, nazik, net.\n"
        f"Not: ödeme tarihleri ve fatura referansları manuel doğrulanmalı."
    )


def _due_at(offset_days: int) -> str:
    return (_now() + timedelta(days=offset_days)).strftime('%Y-%m-%d %H:%M')


def _build_action_rows(targets: list[dict[str, Any]], priorities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    action_id = 1
    for target in targets:
        for priority in priorities:
            action_type = priority['action_type']
            rows.append({
                'action_id': f'ACT-{action_id:04d}',
                'action_type': action_type,
                'priority_score': round(float(target.get('priority_score', 0)) * 0.7 + float(priority['priority_score']) * 0.3, 2),
                'company': target.get('company', ''),
                'email': target.get('email', ''),
                'country': target.get('country', ''),
                'subject': _compose_subject(target, action_type),
                'body_hint': _compose_body(target, action_type),
                'due_at': _due_at(FOLLOWUP_DELAYS.get(action_type, 0)),
                'status': 'READY',
                'source': target.get('source_url', '') or target.get('domain', '') or 'product_action_engine',
                'owner': 'velrix-autopilot',
            })
            action_id += 1
    rows.sort(key=lambda r: (r['priority_score'], r['due_at']), reverse=True)
    return rows


def _build_crm_tasks(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for row in rows[:50]:
        tasks.append({
            'task_id': row['action_id'],
            'company': row['company'],
            'task_type': row['action_type'],
            'owner': row['owner'],
            'due_at': row['due_at'],
            'status': row['status'],
            'notes': row['body_hint'][:220],
        })
    return tasks


def _build_followup_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        if row['action_type'] not in {'followup', 'meeting', 'proposal'}:
            continue
        out.append({
            'followup_id': row['action_id'],
            'company': row['company'],
            'email': row['email'],
            'subject': row['subject'],
            'due_at': row['due_at'],
            'status': row['status'],
            'next_step': 'Send or schedule next touchpoint',
        })
    return out


def _markdown_table(rows: list[dict[str, Any]], limit: int = 12) -> str:
    lines = ['| Company | Action | Priority | Due |', '|---|---|---:|---|']
    for row in rows[:limit]:
        lines.append(f"| {row['company']} | {row['action_type']} | {row['priority_score']} | {row['due_at']} |")
    return '\n'.join(lines)


def _build_proposal_pack(targets: list[dict[str, Any]], rows: list[dict[str, Any]]) -> str:
    top = targets[:5]
    out = [
        '# Velrix Proposal Pack',
        '',
        f'Generated at: `{_now_iso()}`',
        '',
        '## Proposal structure',
        '- Problem',
        '- Current friction',
        '- Velrix value',
        '- Pilot scope',
        '- Expected ROI',
        '- Next steps',
        '',
        '## Priority accounts',
    ]
    for target in top:
        out.append(f"- {target['company']} ({target.get('country', 'Unknown')})")
    out.extend([
        '',
        '## Action cues',
        '- Keep proposal under one page for first contact.',
        '- Use quantified savings and time-to-value language.',
        '- Include one clear CTA: book a short call or start a pilot.',
        '',
        '## Reference actions',
        _markdown_table(rows),
    ])
    return '\n'.join(out)


def _build_meeting_pack(targets: list[dict[str, Any]], rows: list[dict[str, Any]]) -> str:
    top = targets[:5]
    out = [
        '# Velrix Meeting Pack',
        '',
        f'Generated at: `{_now_iso()}`',
        '',
        '## Agenda',
        '1. Confirm pain point',
        '2. Review data sources',
        '3. Confirm pilot scope',
        '4. Define success metrics',
        '5. Agree next milestone',
        '',
        '## Account notes',
    ]
    for target in top:
        out.append(f"- {target['company']}: {target.get('reason', '') or 'No extra note'}")
    out.extend([
        '',
        '## Meeting outcome target',
        '- leave with a named owner',
        '- leave with a data sample / demo request',
        '- leave with a pilot date',
        '',
        '## Reference actions',
        _markdown_table(rows),
    ])
    return '\n'.join(out)


def _build_payment_pack(targets: list[dict[str, Any]]) -> str:
    out = [
        '# Velrix Payment Reminder Pack',
        '',
        f'Generated at: `{_now_iso()}`',
        '',
        '## Reminder guidance',
        '- Use only after invoice / payment stage is valid.',
        '- Keep tone polite and concise.',
        '- Reference agreed scope and dates.',
        '',
        '## Template',
        'Merhaba,',
        '',
        'Anlaşma kapsamında ödeme / faturalama sürecini kısa bir hatırlatma olarak paylaşıyorum.',
        'Uygunsa ödeme tarihini ve ilgili referansı teyit edebilir misiniz?',
        '',
        'Teşekkür ederim,',
        'Velrix AI',
        '',
        '## Target accounts',
    ]
    for target in targets[:10]:
        out.append(f"- {target['company']} — {target.get('email', 'TBD')}")
    return '\n'.join(out)


def _build_next_actions(rows: list[dict[str, Any]]) -> str:
    lines = ['Velrix Next Actions', '']
    for row in rows[:20]:
        lines.append(f"- {row['action_id']} | {row['action_type']} | {row['company']} | due {row['due_at']}")
    return '\n'.join(lines) + '\n'


def main() -> None:
    targets = _extract_targets()
    signals = _extract_product_signals()
    priorities = _derive_priorities(signals)
    action_rows = _build_action_rows(targets, priorities)
    crm_tasks = _build_crm_tasks(action_rows)
    followups = _build_followup_rows(action_rows)

    action_pack = {
        'generated_at': _now_iso(),
        'target_count': len(targets),
        'signal_count': len(signals),
        'action_count': len(action_rows),
        'priorities': priorities,
        'top_targets': targets[:10],
        'default_actions': DEFAULT_ACTIONS,
    }

    _safe_write_json(OUTPUT_ACTION_PACK, action_pack)
    _safe_write_csv(
        OUTPUT_ACTION_QUEUE,
        ['action_id', 'action_type', 'priority_score', 'company', 'email', 'country', 'subject', 'body_hint', 'due_at', 'status', 'source', 'owner'],
        action_rows,
    )
    _safe_write_csv(
        OUTPUT_CRM_TASKS,
        ['task_id', 'company', 'task_type', 'owner', 'due_at', 'status', 'notes'],
        crm_tasks,
    )
    _safe_write_csv(
        OUTPUT_FOLLOWUP_QUEUE,
        ['followup_id', 'company', 'email', 'subject', 'due_at', 'status', 'next_step'],
        followups,
    )

    _safe_write_md(OUTPUT_ACTION_BRIEF, '\n'.join([
        '# Velrix Action Engine Brief',
        '',
        f'Generated at: `{action_pack["generated_at"]}`',
        '',
        f'Targets: **{len(targets)}**',
        f'Actions: **{len(action_rows)}**',
        '',
        '## Top priority actions',
        _markdown_table(action_rows),
    ]) + '\n')
    _safe_write_md(OUTPUT_PROPOSAL_PACK, _build_proposal_pack(targets, action_rows))
    _safe_write_md(OUTPUT_MEETING_PACK, _build_meeting_pack(targets, action_rows))
    _safe_write_md(OUTPUT_PAYMENT_PACK, _build_payment_pack(targets))
    _safe_write_md(OUTPUT_ACCOUNT_PLAN, '\n'.join([
        '# Velrix Account Plan',
        '',
        '## Focus accounts',
        *[f"- {t['company']} ({t.get('country', 'Unknown')})" for t in targets[:10]],
        '',
        '## Operating rule',
        'One account should always have a current CRM note, next step, and scheduled follow-up.',
    ]) + '\n')
    _safe_write_md(OUTPUT_NEXT_ACTIONS, _build_next_actions(action_rows))

    print(f"[actions] {len(action_rows)} actions generated -> {OUTPUT_ACTION_QUEUE}")


if __name__ == '__main__':
    main()
