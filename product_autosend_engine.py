from __future__ import annotations

import csv
import os
import smtplib
import ssl
import time
from contextlib import suppress
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

BASE_DIR = Path(".")
OUTPUT_DIR = BASE_DIR / "product_outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

QUEUE_FILE = OUTPUT_DIR / "velrix_action_queue.csv"
SENT_LOG = OUTPUT_DIR / "velrix_autosend_log.csv"
SENT_BRIEF = OUTPUT_DIR / "velrix_autosend_brief.md"
SUPPRESSION_FILE = BASE_DIR / "suppression_list.txt"

SMTP_HOST = os.environ.get("VELRIX_SMTP_HOST", os.environ.get("SMTP_HOST", "smtp.gmail.com"))
SMTP_PORT = int(os.environ.get("VELRIX_SMTP_PORT", os.environ.get("SMTP_PORT", "587")))
SMTP_USER = os.environ.get("VELRIX_SMTP_USER", os.environ.get("EMAIL_USER", ""))
SMTP_PASS = os.environ.get("VELRIX_SMTP_PASS", os.environ.get("EMAIL_PASS", ""))
REPLY_TO = os.environ.get("VELRIX_REPLY_TO", SMTP_USER or "info@velrix-ai.com")

MIN_PRIORITY = float(os.environ.get("VELRIX_AUTOSEND_MIN_PRIORITY", "50"))
MAX_PER_RUN = int(os.environ.get("VELRIX_AUTOSEND_MAX_PER_RUN", "20"))
DELAY_SECONDS = int(os.environ.get("VELRIX_AUTOSEND_DELAY_SECONDS", "4"))
ENABLE = os.environ.get("VELRIX_AUTOSEND_ENABLED", "1") != "0"
DRY_RUN = os.environ.get("VELRIX_AUTOSEND_DRY_RUN", "0") == "1"

SENDABLE_ACTIONS = {"followup", "proposal", "meeting", "payment_reminder"}
LOCAL_ONLY_ACTIONS = {"crm_task"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def _safe_write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _load_suppression() -> set[str]:
    if not SUPPRESSION_FILE.exists():
        return set()
    try:
        with SUPPRESSION_FILE.open("r", encoding="utf-8") as f:
            return {line.strip().lower() for line in f if line.strip()}
    except Exception:
        return set()


def _smtp_connection() -> smtplib.SMTP:
    ctx = ssl.create_default_context()
    ports = [int(SMTP_PORT)]
    if 587 not in ports:
        ports.append(587)
    if 465 not in ports:
        ports.append(465)
    attempts: list[str] = []
    last_exc = None
    for port in ports:
        try:
            if port == 465:
                conn = smtplib.SMTP_SSL(SMTP_HOST, port, timeout=30, context=ctx)
            else:
                conn = smtplib.SMTP(SMTP_HOST, port, timeout=30)
                conn.ehlo()
                conn.starttls(context=ctx)
                conn.ehlo()
            conn.login(SMTP_USER, SMTP_PASS)
            print(f'[autosend] SMTP connected on {SMTP_HOST}:{port}')
            return conn
        except (OSError, smtplib.SMTPException) as exc:
            last_exc = exc
            msg = f"{port}:{exc.__class__.__name__}:{exc}"
            attempts.append(msg)
            print(f'[autosend] SMTP failed on {SMTP_HOST}:{port} -> {exc.__class__.__name__}: {exc}')
    err = last_exc if last_exc else smtplib.SMTPServerDisconnected('No SMTP port worked')
    setattr(err, "last_detail", " | ".join(attempts) if attempts else str(err))
    raise err


def _compose_subject(row: dict[str, str]) -> str:
    subject = _clean(row.get("subject", ""))
    if subject:
        return subject
    action_type = _clean(row.get("action_type", "followup"))
    company = _clean(row.get("company", "Unknown Company"))
    if action_type == "followup":
        return f"Nazik takip | {company}"
    if action_type == "proposal":
        return f"Teklif / pilot paketi | {company}"
    if action_type == "meeting":
        return f"Kısa görüşme notu | {company}"
    if action_type == "payment_reminder":
        return f"Ödeme / fatura hazırlığı | {company}"
    return f"Velrix AI | {company}"


def _compose_body(row: dict[str, str]) -> str:
    company = _clean(row.get("company", "Unknown Company"))
    action_type = _clean(row.get("action_type", "followup"))
    note = _clean(row.get("body_hint", ""))
    reason = note or "Sahadan gelen sinyallere göre kişiselleştirilmiş temas."

    if action_type == "followup":
        core = f"{company} ile önceki temasın kısa bir takibi.\n\n{reason}\n\nUygunsa yanıt verip doğru kişiyle ilerleyelim."
    elif action_type == "proposal":
        core = f"{company} için kısa teklif / pilot paketi.\n\n{reason}\n\nİsterseniz tek sayfalık pilot kapsamını da paylaşabilirim."
    elif action_type == "meeting":
        core = f"{company} ile kısa bir görüşme notu ve agenda.\n\n{reason}\n\nUygunsa 15 dakikalık bir zaman aralığı önerebiliriz."
    elif action_type == "payment_reminder":
        core = f"{company} için kısa ödeme / fatura hatırlatması.\n\n{reason}\n\nSorun varsa birlikte netleştirebiliriz."
    else:
        core = f"{company} için kısa operasyon notu.\n\n{reason}"

    return f"Merhaba,\n\n{core}\n\nSelamlar,\nVelrix AI"


def _load_queue() -> tuple[list[dict[str, str]], list[str]]:
    rows = _safe_read_csv(QUEUE_FILE)
    if not rows:
        return [], []
    fieldnames = list(rows[0].keys())
    if "send_status" not in fieldnames:
        fieldnames.append("send_status")
    if "sent_at" not in fieldnames:
        fieldnames.append("sent_at")
    if "send_result" not in fieldnames:
        fieldnames.append("send_result")
    return rows, fieldnames


def _eligible_rows(rows: list[dict[str, str]], suppression: set[str]) -> list[dict[str, str]]:
    eligible: list[dict[str, str]] = []
    for row in rows:
        email = _clean(row.get("email", "")).lower()
        company = _clean(row.get("company", "Unknown Company"))
        action_type = _clean(row.get("action_type", "followup")).lower()
        priority = float(_clean(row.get("priority_score", "0")) or 0)
        if not email or email in suppression:
            continue
        if action_type not in SENDABLE_ACTIONS:
            continue
        if priority < MIN_PRIORITY:
            continue
        eligible.append(row)
    return eligible[:MAX_PER_RUN]


def _write_log(rows: list[dict[str, str]]) -> None:
    if not rows:
        return
    fieldnames = ["sent_at", "email", "company", "action_type", "subject", "result"]
    log_rows = [
        {
            "sent_at": _now_iso(),
            "email": _clean(row.get("email", "")),
            "company": _clean(row.get("company", "")),
            "action_type": _clean(row.get("action_type", "")),
            "subject": _compose_subject(row),
            "result": _clean(row.get("send_result", "SENT")),
        }
        for row in rows
    ]
    if SENT_LOG.exists():
        existing = _safe_read_csv(SENT_LOG)
        log_rows = existing + log_rows
    _safe_write_csv(SENT_LOG, fieldnames, log_rows)


def _brief(rows: list[dict[str, str]], skipped_local: int, note: str = "") -> str:
    lines = [
        "# Velrix Autosend Brief",
        "",
        f"Generated at: `{_now_iso()}`",
        "",
        f"Sent: **{len(rows)}**",
        f"Local-only skipped: **{skipped_local}**",
    ]
    if note:
        lines.extend(["", f"Note: {note}"])
    lines.extend(["", "## Sent rows"])
    for row in rows[:20]:
        lines.append(f"- {row.get('email', '')} | {row.get('company', '')} | {row.get('action_type', '')}")
    return "\n".join(lines) + "\n"



def _send_via_https_api(recipient: str, subject: str, body: str) -> tuple[bool, str]:
    import json
    import urllib.request
    import urllib.error

    resend_key = os.environ.get("RESEND_API_KEY", "").strip()
    brevo_key = os.environ.get("BREVO_API_KEY", "").strip()
    from_addr = os.environ.get("VELRIX_FROM_EMAIL", "").strip() or REPLY_TO or SMTP_USER

    if resend_key:
        payload = {
            "from": f"Velrix AI <{from_addr}>",
            "to": [recipient],
            "reply_to": REPLY_TO or from_addr,
            "subject": subject,
            "text": body,
        }
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {resend_key}",
                "Content-Type": "application/json",
                "User-Agent": "Velrix-Hunter/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                if 200 <= resp.status < 300:
                    return True, "resend"
                return False, f"resend_http_{resp.status}"
        except urllib.error.HTTPError as exc:
            return False, f"resend_http_{exc.code}"
        except Exception as exc:
            return False, f"resend_err:{exc.__class__.__name__}"

    if brevo_key:
        payload = {
            "sender": {"name": "Velrix AI", "email": from_addr},
            "to": [{"email": recipient}],
            "replyTo": {"email": REPLY_TO or from_addr},
            "subject": subject,
            "textContent": body,
        }
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "api-key": brevo_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "Velrix-Hunter/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                if 200 <= resp.status < 300:
                    return True, "brevo"
                return False, f"brevo_http_{resp.status}"
        except urllib.error.HTTPError as exc:
            return False, f"brevo_http_{exc.code}"
        except Exception as exc:
            return False, f"brevo_err:{exc.__class__.__name__}"

    return False, "no_api_key"


def run_autosend() -> None:
    if not ENABLE:
        print("[autosend] disabled by env flag.")
        _safe_write_text(SENT_BRIEF, _brief([], 0, "disabled"))
        return

    if not QUEUE_FILE.exists():
        print(f"[autosend] '{QUEUE_FILE}' bulunamadı. Önce product_action_engine çalıştır.")
        _safe_write_text(SENT_BRIEF, _brief([], 0, "queue missing"))
        return

    rows, fieldnames = _load_queue()
    suppression = _load_suppression()
    to_send = _eligible_rows(rows, suppression)
    skipped_local = sum(1 for r in rows if _clean(r.get("action_type", "")).lower() in LOCAL_ONLY_ACTIONS)

    print(f"=== VELRIX AUTOSEND ENGINE (DRY_RUN={DRY_RUN}) ===")
    print(f"Queue rows: {len(rows)} | eligible: {len(to_send)} | local-only: {skipped_local}\n")

    if not SMTP_USER or not SMTP_PASS:
        print("[autosend] SMTP kullanıcı/parola tanımlı değil. Gönderim atlandı.")
        _safe_write_text(SENT_BRIEF, _brief([], skipped_local, "smtp credentials missing"))
        return

    sent_rows: list[dict[str, str]] = []
    if DRY_RUN:
        for row in to_send:
            print(f"[DRY_RUN] {row.get('email')} | {row.get('company')} | {row.get('action_type')} | {row.get('subject')}")
        _safe_write_text(SENT_BRIEF, _brief(to_send, skipped_local, "dry run"))
        return

    has_https_api = bool(os.environ.get("RESEND_API_KEY", "").strip() or os.environ.get("BREVO_API_KEY", "").strip())
    if has_https_api:
        api_errors: list[str] = []
        for idx, row in enumerate(to_send):
            recipient = _clean(row.get("email", ""))
            if not recipient:
                continue
            subj = _compose_subject(row)
            body = _compose_body(row)
            ok, via = _send_via_https_api(recipient, subj, body)
            if ok:
                row["send_status"] = "SENT"
                row["sent_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
                row["send_result"] = f"SENT:{via}"
                sent_rows.append(row)
                print(f"[SENT:{via}] {recipient} | {row.get('company', '')} | {row.get('action_type', '')}")
                if idx < len(to_send) - 1:
                    time.sleep(DELAY_SECONDS)
            else:
                api_errors.append(f"{recipient}:{via}")
                print(f"[autosend] HTTPS API failed for {recipient} -> {via}")
        if not sent_rows and api_errors:
            note = f"https send skipped: {' | '.join(api_errors[:5])}"
            _safe_write_text(SENT_BRIEF, _brief([], skipped_local, note))
            return
    else:
        try:
            with _smtp_connection() as smtp:
                for idx, row in enumerate(to_send):
                    recipient = _clean(row.get("email", ""))
                    if not recipient:
                        continue

                    msg = EmailMessage()
                    msg["From"] = f"Velrix AI <{SMTP_USER}>"
                    msg["To"] = recipient
                    msg["Reply-To"] = REPLY_TO
                    msg["Subject"] = _compose_subject(row)
                    msg.set_content(_compose_body(row))

                    smtp.send_message(msg)
                    row["send_status"] = "SENT"
                    row["sent_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
                    row["send_result"] = "SENT"
                    sent_rows.append(row)
                    print(f"[SENT] {recipient} | {row.get('company', '')} | {row.get('action_type', '')}")

                    if idx < len(to_send) - 1:
                        time.sleep(DELAY_SECONDS)
        except (OSError, smtplib.SMTPException) as exc:
            err_detail = getattr(exc, "last_detail", None) or f"{exc.__class__.__name__}: {exc}"
            note = f"smtp send skipped: {err_detail} (host={SMTP_HOST} port={SMTP_PORT})"
            print(f"[autosend] {note}")
            _safe_write_text(SENT_BRIEF, _brief([], skipped_local, note))
            return

    sent_keys = {(r.get("action_id", ""), _clean(r.get("email", "")).lower()) for r in sent_rows}
    for row in rows:
        key = (row.get("action_id", ""), _clean(row.get("email", "")).lower())
        if key in sent_keys:
            row["send_status"] = "SENT"
            row["sent_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
            row["send_result"] = "SENT"
        else:
            row.setdefault("send_status", "READY")
            row.setdefault("send_result", "PENDING")
            row.setdefault("sent_at", "")

    _safe_write_csv(QUEUE_FILE, fieldnames, rows)
    _write_log(sent_rows)
    _safe_write_text(SENT_BRIEF, _brief(sent_rows, skipped_local))
    print(f"\n[autosend] sent={len(sent_rows)} | queue updated: {QUEUE_FILE}")


if __name__ == "__main__":
    run_autosend()


