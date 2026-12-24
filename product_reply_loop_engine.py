from __future__ import annotations

import csv
import email
import imaplib
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path('.')
OUTPUT_DIR = BASE_DIR / 'product_outputs'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MATCHES_FILE = BASE_DIR / 'matches_ready.csv'
AUTOSEND_LOG = OUTPUT_DIR / 'velrix_autosend_log.csv'
SUPPRESSION_FILE = BASE_DIR / 'suppression_list.txt'

OUTPUT_PACK = OUTPUT_DIR / 'velrix_reply_loop_pack.json'
OUTPUT_BRIEF = OUTPUT_DIR / 'velrix_reply_loop_brief.md'
OUTPUT_QUEUE = OUTPUT_DIR / 'velrix_reply_loop_queue.csv'
OUTPUT_CRM = OUTPUT_DIR / 'velrix_reply_loop_crm.csv'
OUTPUT_FOLLOWUPS = OUTPUT_DIR / 'velrix_reply_loop_followups.csv'
OUTPUT_HOT_LEADS = OUTPUT_DIR / 'velrix_reply_loop_hot_leads.csv'
OUTPUT_BOUNCES = OUTPUT_DIR / 'velrix_reply_loop_bounces.csv'
OUTPUT_UPDATE_LOG = OUTPUT_DIR / 'velrix_reply_loop_updates.csv'

IMAP_HOST = os.environ.get('VELRIX_IMAP_HOST', os.environ.get('IMAP_HOST', 'imap.gmail.com'))
IMAP_PORT = int(os.environ.get('VELRIX_IMAP_PORT', os.environ.get('IMAP_PORT', '993')))
IMAP_USER = os.environ.get('VELRIX_IMAP_USER', os.environ.get('EMAIL_USER', ''))
IMAP_PASS = os.environ.get('VELRIX_IMAP_PASS', os.environ.get('EMAIL_PASS', ''))
IMAP_FOLDER = os.environ.get('VELRIX_IMAP_FOLDER', 'INBOX')
MAX_MESSAGES = int(os.environ.get('VELRIX_REPLY_LOOP_MAX_MESSAGES', '120'))

OPT_OUT_WORDS = (
    'unsubscribe', 'remove me', 'opt out', 'opt-out', 'stop emailing', 'not interested',
    'no thanks', 'do not contact', 'please remove', 'remove our email'
)
HOT_RSQ_WORDS = (
    'drawing', 'step file', 'bom', 'rfq', 'quote', 'pricing', 'price', 'lead time',
    'ncnda', 'nda', 'capacity', 'part number', 'specification', 'sample order', 'prototype'
)
BOUNCE_SENDERS = ('mailer-daemon', 'postmaster', 'delivery subsystem')
REPLY_HINTS = ('re:', 'reply', 'follow up', 'can we', 'send', 'call', 'meeting', 'demo')


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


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


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _safe_write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def _load_suppression() -> set[str]:
    if not SUPPRESSION_FILE.exists():
        return set()
    try:
        with SUPPRESSION_FILE.open('r', encoding='utf-8') as f:
            return {line.strip().lower() for line in f if line.strip()}
    except Exception:
        return set()


def _append_suppression(addr: str) -> bool:
    addr = _clean(addr).lower()
    if not addr:
        return False
    suppression = _load_suppression()
    if addr in suppression:
        return False
    with SUPPRESSION_FILE.open('a', encoding='utf-8') as f:
        f.write(addr + '\n')
    return True


def _decode_header_value(val: str | None) -> str:
    if not val:
        return ''
    try:
        out: list[str] = []
        for text, enc in email.header.decode_header(val):
            if isinstance(text, bytes):
                out.append(text.decode(enc or 'utf-8', errors='ignore'))
            else:
                out.append(str(text))
        return ' '.join(out)
    except Exception:
        return val or ''


def _extract_email_addr(raw: str | None) -> str:
    m = re.search(r'[\w\.\-\+]+@[\w\.\-]+\.\w+', raw or '')
    return m.group(0).lower() if m else ''


def _get_body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == 'text/plain' and 'attachment' not in str(part.get('Content-Disposition', '')):
                try:
                    payload = part.get_payload(decode=True) or b''
                    return payload.decode(part.get_content_charset() or 'utf-8', errors='ignore')
                except Exception:
                    return ''
    else:
        try:
            payload = msg.get_payload(decode=True) or b''
            return payload.decode(msg.get_content_charset() or 'utf-8', errors='ignore')
        except Exception:
            return ''
    return ''


def _load_matches() -> tuple[list[dict[str, str]], list[str]]:
    rows = _safe_read_csv(MATCHES_FILE)
    fieldnames = list(rows[0].keys()) if rows else []
    for extra in (
        'reply_status', 'reply_at', 'reply_note', 'followup_status', 'hot_lead',
        'bounce_status', 'close_loop_status', 'last_activity_at', 'crm_stage',
    ):
        if extra not in fieldnames:
            fieldnames.append(extra)
    return rows, fieldnames


def _load_sent_log() -> list[dict[str, str]]:
    return _safe_read_csv(AUTOSEND_LOG)


def _imap_connect() -> imaplib.IMAP4_SSL:
    conn = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
    conn.login(IMAP_USER, IMAP_PASS)
    return conn


def _index_targets(rows: list[dict[str, str]]) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    by_email: dict[str, dict[str, str]] = {}
    by_domain: dict[str, dict[str, str]] = {}
    for row in rows:
        email_addr = _clean(row.get('buyer_email', '')).lower()
        domain = _clean(row.get('buyer_domain', '')).lower()
        if email_addr:
            by_email[email_addr] = row
        if domain:
            by_domain[domain] = row
    return by_email, by_domain


def _classify_message(sender: str, subject: str, body: str) -> tuple[str, str]:
    blob = f"{subject} {body}".lower()
    if any(b in sender for b in BOUNCE_SENDERS) or 'delivery status notification' in subject.lower() or 'undelivered' in subject.lower():
        return 'BOUNCED', 'bounce or delivery failure detected'
    if any(word in blob for word in OPT_OUT_WORDS):
        return 'OPT_OUT', 'opt-out or do-not-contact language detected'
    if any(word in blob for word in HOT_RSQ_WORDS):
        return 'RFQ_HOT', 'high-intent buying signal detected'
    if any(word in blob for word in REPLY_HINTS) or subject.lower().startswith('re:'):
        return 'REPLIED', 'reply or follow-up intent detected'
    return 'REPLIED', 'general reply detected'


def _build_action_rows(updated_rows: list[dict[str, str]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    queue: list[dict[str, Any]] = []
    crm: list[dict[str, Any]] = []
    followups: list[dict[str, Any]] = []
    hot: list[dict[str, Any]] = []
    bounces: list[dict[str, Any]] = []

    for row in updated_rows:
        status = _clean(row.get('reply_status', '')).upper()
        action_id = row.get('action_id', '')
        company = _clean(row.get('buyer_company', row.get('company', 'Unknown Company')))
        email_addr = _clean(row.get('buyer_email', row.get('email', '')))
        subject = _clean(row.get('email_subject', row.get('subject', '')))
        score = _clean(row.get('match_score', row.get('priority_score', '0')))
        now = _now_iso()

        if status == 'RFQ_HOT':
            queue.append({
                'action_id': f'{action_id}-HOT',
                'action_type': 'hot_lead',
                'company': company,
                'email': email_addr,
                'subject': f'Sıcak fırsat notu | {company}',
                'body_hint': 'Immediate human follow-up recommended.',
                'due_at': now,
                'priority_score': score,
                'status': 'READY',
                'source': 'reply_loop_engine',
                'owner': 'velrix-autopilot',
            })
            hot.append({
                'company': company,
                'email': email_addr,
                'reply_status': status,
                'reason': row.get('reply_note', 'high intent'),
            })
            crm.append({
                'task_id': f'{action_id}-CRM',
                'company': company,
                'task_type': 'hot_lead_followup',
                'owner': 'velrix-autopilot',
                'due_at': now,
                'status': 'READY',
                'notes': f'RFQ hot reply. Email: {email_addr}.',
            })
        elif status == 'REPLIED':
            queue.append({
                'action_id': f'{action_id}-FUP',
                'action_type': 'followup',
                'company': company,
                'email': email_addr,
                'subject': f'Nazik takip | {company}',
                'body_hint': 'Reply received; send a concise next step.',
                'due_at': now,
                'priority_score': score,
                'status': 'READY',
                'source': 'reply_loop_engine',
                'owner': 'velrix-autopilot',
            })
            followups.append({
                'followup_id': f'{action_id}-FUP',
                'company': company,
                'email': email_addr,
                'subject': subject or f'Nazik takip | {company}',
                'due_at': now,
                'status': 'READY',
                'next_step': 'Draft concise reply and schedule next touchpoint',
            })
            crm.append({
                'task_id': f'{action_id}-CRM',
                'company': company,
                'task_type': 'replied_lead',
                'owner': 'velrix-autopilot',
                'due_at': now,
                'status': 'READY',
                'notes': f'Replied lead, continue with next step. Email: {email_addr}.',
            })
        elif status == 'OPT_OUT':
            crm.append({
                'task_id': f'{action_id}-STOP',
                'company': company,
                'task_type': 'suppression_update',
                'owner': 'velrix-autopilot',
                'due_at': now,
                'status': 'READY',
                'notes': f'Add {email_addr} to suppression and stop outreach.',
            })
        elif status == 'BOUNCED':
            bounces.append({
                'company': company,
                'email': email_addr,
                'reply_status': status,
                'reason': 'delivery failure',
            })
            crm.append({
                'task_id': f'{action_id}-BOUNCE',
                'company': company,
                'task_type': 'bounce_cleanup',
                'owner': 'velrix-autopilot',
                'due_at': now,
                'status': 'READY',
                'notes': f'Bounce detected; review address or domain. Email: {email_addr}.',
            })

    return queue, crm, followups, hot, bounces


def main() -> None:
    if not MATCHES_FILE.exists():
        print(f"[reply-loop] '{MATCHES_FILE}' bulunamadı.")
        return
    if not IMAP_USER or not IMAP_PASS:
        print('[reply-loop] IMAP kullanıcı/parola tanımlı değil.')
        return

    rows, fieldnames = _load_matches()
    sent_log = _load_sent_log()
    by_email, by_domain = _index_targets(rows)
    updates = Counter()
    classified_events: list[dict[str, Any]] = []

    try:
        mail = _imap_connect()
        mail.select(IMAP_FOLDER)
        status, data = mail.search(None, 'ALL')
        msg_ids = data[0].split()[-MAX_MESSAGES:] if status == 'OK' and data and data[0] else []

        for mid in msg_ids:
            res, msg_data = mail.fetch(mid, '(RFC822)')
            if res != 'OK' or not msg_data or not isinstance(msg_data[0], tuple):
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            sender = _extract_email_addr(_decode_header_value(msg.get('From', '')))
            subject = _decode_header_value(msg.get('Subject', ''))
            body = _get_body(msg)
            status_key, reason = _classify_message(sender, subject, body)

            target = by_email.get(sender)
            if not target and '@' in sender:
                target = by_domain.get(sender.split('@', 1)[1])
            if not target:
                continue
            if _clean(target.get('reply_status', '')).upper() in {'OPT_OUT', 'BOUNCED'}:
                continue

            target['reply_status'] = status_key
            target['reply_at'] = _now_iso()
            target['reply_note'] = reason
            target['close_loop_status'] = status_key
            target['last_activity_at'] = _now_iso()
            target['crm_stage'] = 'closed_loop' if status_key in {'OPT_OUT', 'BOUNCED'} else 'active_replied'
            updates[status_key] += 1
            classified_events.append({
                'sender': sender,
                'company': target.get('buyer_company', target.get('company', '')),
                'status': status_key,
                'reason': reason,
                'subject': subject,
            })

            if status_key == 'OPT_OUT':
                if _append_suppression(target.get('buyer_email', sender)):
                    updates['SUPPRESSION'] += 1
            elif status_key == 'BOUNCED':
                if _append_suppression(target.get('buyer_email', sender)):
                    updates['SUPPRESSION'] += 1

        mail.logout()
    except Exception as exc:
        print(f'[reply-loop] IMAP error: {exc}')
        return

    if updates:
        with MATCHES_FILE.open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    queue_rows, crm_rows, followup_rows, hot_rows, bounce_rows = _build_action_rows(rows)

    if queue_rows:
        q_fields = ['action_id', 'action_type', 'company', 'email', 'subject', 'body_hint', 'due_at', 'priority_score', 'status', 'source', 'owner']
        _safe_write_csv(OUTPUT_QUEUE, q_fields, queue_rows)
    if crm_rows:
        c_fields = ['task_id', 'company', 'task_type', 'owner', 'due_at', 'status', 'notes']
        _safe_write_csv(OUTPUT_CRM, c_fields, crm_rows)
    if followup_rows:
        f_fields = ['followup_id', 'company', 'email', 'subject', 'due_at', 'status', 'next_step']
        _safe_write_csv(OUTPUT_FOLLOWUPS, f_fields, followup_rows)
    if hot_rows:
        h_fields = ['company', 'email', 'reply_status', 'reason']
        _safe_write_csv(OUTPUT_HOT_LEADS, h_fields, hot_rows)
    if bounce_rows:
        b_fields = ['company', 'email', 'reply_status', 'reason']
        _safe_write_csv(OUTPUT_BOUNCES, b_fields, bounce_rows)

    update_rows = []
    for item in classified_events:
        update_rows.append({
            'at': _now_iso(),
            'sender': item['sender'],
            'company': item['company'],
            'status': item['status'],
            'reason': item['reason'],
            'subject': item['subject'],
        })
    if update_rows:
        _safe_write_csv(OUTPUT_UPDATE_LOG, ['at', 'sender', 'company', 'status', 'reason', 'subject'], update_rows)

    brief = [
        '# Velrix Reply Loop Brief',
        '',
        f'Generated at: `{_now_iso()}`',
        '',
        f"Matched replies: **{updates.get('REPLIED', 0)}**",
        f"Hot RFQ replies: **{updates.get('RFQ_HOT', 0)}**",
        f"Opt-outs: **{updates.get('OPT_OUT', 0)}**",
        f"Bounces: **{updates.get('BOUNCED', 0)}**",
        f"Suppression updates: **{updates.get('SUPPRESSION', 0)}**",
        '',
        '## Next actions',
        '- hot RFQ reply -> immediate human follow-up',
        '- general reply -> continue the thread and schedule next touchpoint',
        '- opt-out or bounce -> suppress and stop outreach',
    ]
    _safe_write_text(OUTPUT_BRIEF, '\n'.join(brief) + '\n')

    payload = {
        'generated_at': _now_iso(),
        'updates': dict(updates),
        'events': classified_events[:100],
        'sent_log_rows': len(sent_log),
        'matches_rows': len(rows),
        'queue_rows': len(queue_rows),
        'crm_rows': len(crm_rows),
        'followup_rows': len(followup_rows),
        'hot_rows': len(hot_rows),
        'bounce_rows': len(bounce_rows),
    }
    _safe_write_json(OUTPUT_PACK, payload)
    print(f"[reply-loop] REPLIED={updates.get('REPLIED', 0)} | HOT={updates.get('RFQ_HOT', 0)} | OPT_OUT={updates.get('OPT_OUT', 0)} | BOUNCED={updates.get('BOUNCED', 0)}")


if __name__ == '__main__':
    main()
