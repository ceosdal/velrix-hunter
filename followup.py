import csv
import os
import smtplib
import ssl
import time
from datetime import datetime
from email.message import EmailMessage

MATCHES_FILE = "matches_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"

# Güvenlik Kilitleri
DRY_RUN = False  # Gerçek gönderim için False yap
FU1_DAYS = 3  # 1. takip günü
FU2_DAYS = 7  # 2. (son) takip günü
MAX_PER_RUN = 3
DELAY_SECONDS = 8

SMTP_HOST = os.environ.get("VELRIX_SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("VELRIX_SMTP_PORT", "587"))
SMTP_USER = os.environ.get("VELRIX_SMTP_USER", "")
SMTP_PASS = os.environ.get("VELRIX_SMTP_PASS", "")
REPLY_TO = os.environ.get("VELRIX_REPLY_TO", "info@velrix-ai.com")


def load_suppression():
    if not os.path.exists(SUPPRESSION_FILE):
        return set()
    with open(SUPPRESSION_FILE, "r", encoding="utf-8") as f:
        return {line.strip().lower() for line in f if line.strip()}


def connect_smtp():
    ctx = ssl.create_default_context()
    if SMTP_PORT == 465:
        conn = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=20, context=ctx)
    else:
        conn = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20)
        conn.ehlo()
        conn.starttls(context=ctx)
        conn.ehlo()
    conn.login(SMTP_USER, SMTP_PASS)
    return conn


def build_followup(row, stage):
    company = row.get("buyer_company", "Team")
    certs = row.get("supplier_certs", "ISO 9001")
    if stage == 1:
        subject = f"Re: {row.get('email_subject', f'Capacity match for {company}')}"
        body = f"""Hi {company} Team,

Quick follow-up on my note from a few days ago regarding our pre-matched {certs} capacity slot in Türkiye (Kocaeli & Istanbul hub).

If you have an upcoming RFQ or overflow batch, sharing a single drawing/BOM under mutual NCNDA is enough for us to return a 24-hour cost & lead-time benchmark.

Best regards,
İlkay Yıldız
Founder, Velrix AI
info@velrix-ai.com

---
Reply "stop" to opt out."""
    else:
        subject = f"Final check-in: {certs} benchmark for {company}"
        body = f"""Hi {company} Team,

I don't want to clutter your inbox, so I'll close the loop here unless it's useful to keep a backup {certs} supplier on file for peak demand.

Feel free to reply whenever you need a 24-hour benchmark quote: https://sourcing.velrix-ai.tech

Best regards,
İlkay Yıldız
Founder, Velrix AI
info@velrix-ai.com"""
    return subject, body


def run_followup():
    if not os.path.exists(MATCHES_FILE):
        print(f"[HATA] '{MATCHES_FILE}' bulunamadı.")
        return

    suppression = load_suppression()
    with open(MATCHES_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
        fieldnames = list(rows[0].keys()) if rows else []

    for extra in ("followup_stage", "last_followup_at", "reply_status"):
        if extra not in fieldnames:
            fieldnames.append(extra)

    now = datetime.now()
    queue = []

    for r in rows:
        if (r.get("send_status") or "").strip().upper() != "SENT":
            continue
        reply_st = (r.get("reply_status") or "").strip().upper()
        if reply_st in ("REPLIED", "OPT_OUT"):
            continue
        email = (r.get("buyer_email") or "").strip().lower()
        if not email or email in suppression:
            continue

        sent_at_str = (r.get("sent_at") or "").strip()
        if not sent_at_str:
            continue
        try:
            sent_dt = datetime.strptime(sent_at_str, "%Y-%m-%d %H:%M")
        except ValueError:
            continue

        days_passed = (now - sent_dt).days
        stage_done = int(r.get("followup_stage") or 0)

        next_stage = None
        if stage_done == 0 and days_passed >= FU1_DAYS:
            next_stage = 1
        elif stage_done == 1 and days_passed >= FU2_DAYS:
            next_stage = 2

        if next_stage:
            queue.append((r, next_stage, days_passed))

    print(f"=== VELRIX AI FOLLOW-UP (DRY_RUN={DRY_RUN}) ===")
    print(f"Takip zamanı gelen firma : {len(queue)}")

    if not queue:
        print("Şu an 3. veya 7. günü dolan bekleyen gönderim yok.")
        return

    to_process = queue[:MAX_PER_RUN]
    if DRY_RUN:
        for r, stg, days in to_process:
            subj, _ = build_followup(r, stg)
            print(f"[DRY_RUN FU{stg}] {r['buyer_email']} ({r['buyer_company']}) - {days} gün geçti | Konu: {subj}")
        return

    if not SMTP_USER or not SMTP_PASS:
        print("[HATA] VELRIX_SMTP_USER veya VELRIX_SMTP_PASS tanımlı değil.")
        return

    sent = 0
    try:
        with connect_smtp() as smtp:
            for idx, (r, stg, _) in enumerate(to_process):
                subj, body = build_followup(r, stg)
                msg = EmailMessage()
                msg["From"] = f"İlkay Yıldız | Velrix AI <{SMTP_USER}>"
                msg["To"] = r["buyer_email"]
                msg["Reply-To"] = REPLY_TO
                msg["Subject"] = subj
                msg.set_content(body)
                smtp.send_message(msg)

                r["followup_stage"] = str(stg)
                r["last_followup_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                sent += 1
                print(f"[FU{stg} SENT] {r['buyer_email']} ({r['buyer_company']})")
                if idx < len(to_process) - 1:
                    time.sleep(DELAY_SECONDS)
    except (OSError, smtplib.SMTPException) as exc:
        print(f"[HATA] SMTP takip gönderimi yapılamadı: {exc}")
        return

    with open(MATCHES_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nToplam takip maili gönderildi: {sent}")


if __name__ == "__main__":
    run_followup()
