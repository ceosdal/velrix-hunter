import csv
import json
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage

MEMORY_FILE = "alerted_hot_leads.json"
MATCHES_FILE = "matches_ready.csv"
TEMPLATE_FILE = "ncnda_reply_template.txt"

SMTP_HOST = os.getenv("VELRIX_SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("VELRIX_SMTP_PORT", "587"))
SMTP_USER = os.getenv("VELRIX_SMTP_USER", "")
SMTP_PASS = os.getenv("VELRIX_SMTP_PASS", "")
ALERT_TO = os.getenv("VELRIX_REPLY_TO", SMTP_USER or "info@velrix-ai.com")


def load_alerted():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()


def save_alerted(data):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(data)), f, ensure_ascii=False, indent=2)


def load_template():
    if os.path.exists(TEMPLATE_FILE):
        with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
            return f.read()
    return (
        "Hi {{contact_name}},\n\n"
        "Thank you for getting back to us. Before sharing any drawings/STEP/BOM, "
        "please confirm if you prefer your mutual NCNDA or ours.\n\n"
        "Best regards,\nVelrix AI"
    )


def send_alert(company, buyer_email, reply_note, draft_text):
    msg = EmailMessage()
    msg["From"] = f"Velrix AI Alert <{SMTP_USER}>"
    msg["To"] = ALERT_TO
    msg["Subject"] = f"SICAK RFQ ALARMI: {company} ({buyer_email})"
    body = f"""YENI SICAK RFQ YAKALANDI!
Tarih  : {datetime.now().strftime('%Y-%m-%d %H:%M')}
Firma  : {company}
E-posta: {buyer_email}
Not    : {reply_note}

--- HEMEN GONDEREBILECEGIN NCNDA YANITI ---
{draft_text}
"""
    msg.set_content(body)
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)


def run_alerts():
    if not os.path.exists(MATCHES_FILE):
        print(f"[BILGI] {MATCHES_FILE} bulunamadi.")
        return

    alerted = load_alerted()
    template = load_template()
    sent_alerts = 0

    with open(MATCHES_FILE, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            status = (row.get("reply_status") or row.get("status") or "").upper()
            if "RFQ_HOT" not in status:
                continue
            email = (row.get("buyer_email") or "").strip().lower()
            company = (row.get("buyer_company") or "Bilinmeyen Firma").strip()
            key = f"{company}|{email}"
            if key in alerted:
                continue

            draft = (
                template.replace("{{company}}", company)
                .replace("{{contact_name}}", company + " Team")
            )
            note = row.get("reply_note") or status
            print(f"  [HOT ALARM] {company} ({email})")
            if SMTP_USER and SMTP_PASS:
                try:
                    send_alert(company, email, note, draft)
                    alerted.add(key)
                    sent_alerts += 1
                except Exception as e:
                    print(f"  [HATA] Alarm gonderilemedi: {e}")
            else:
                print("  [BILGI] SMTP ortami yok, lokalde sadece loglandi.")

    save_alerted(alerted)
    print(f"=== HOT LEAD ALARM OZET === Gonderilen yeni alarm: {sent_alerts}")


if __name__ == "__main__":
    run_alerts()
