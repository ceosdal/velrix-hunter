import csv
import os
import smtplib
import time
from datetime import datetime
from email.message import EmailMessage

LEADS_FILE = "leads_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"

DRY_RUN = True
MAX_PER_RUN = 3

SMTP_HOST = os.getenv("VELRIX_SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("VELRIX_SMTP_PORT", "465"))
SMTP_USER = os.getenv("VELRIX_SMTP_USER", "")
SMTP_PASS = os.getenv("VELRIX_SMTP_PASS", "")
REPLY_TO = os.getenv("VELRIX_REPLY_TO", SMTP_USER)


def load_suppression():
    if not os.path.exists(SUPPRESSION_FILE):
        return set()
    with open(SUPPRESSION_FILE, "r", encoding="utf-8") as f:
        return {line.strip().lower() for line in f if line.strip()}


def run_sender():
    if not os.path.exists(LEADS_FILE):
        print(f"[HATA] '{LEADS_FILE}' bulunamadı.")
        return

    suppressed = load_suppression()
    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    for col in ("sent_at", "follow_up_stage"):
        if col not in fieldnames:
            fieldnames.append(col)

    ready_indices = [
        i for i, r in enumerate(rows)
        if r.get("status") == "READY_TO_SEND"
        and r.get("email_found")
        and r["email_found"].strip().lower() not in suppressed
    ][:MAX_PER_RUN]

    if not ready_indices:
        print("Gönderime hazır (READY_TO_SEND) yeni firma yok.")
        return

    smtp_conn = None
    if not DRY_RUN:
        if not SMTP_USER or not SMTP_PASS:
            print("[HATA] Gerçek gönderim için VELRIX_SMTP_USER ve VELRIX_SMTP_PASS ayarlanmalı.")
            return
        smtp_conn = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT)
        smtp_conn.login(SMTP_USER, SMTP_PASS)

    sent_count = 0
    try:
        for idx, row_i in enumerate(ready_indices, start=1):
            r = rows[row_i]
            to_email = r["email_found"].strip()
            subject = r["email_subject"]
            body = r["email_body"]

            if DRY_RUN:
                print(f"[{idx}] TEST MODU -> Kime: {to_email} | Konu: {subject}")
                continue

            msg = EmailMessage()
            msg["From"] = f"Ilkay Yildiz - Velrix AI <{SMTP_USER}>"
            msg["To"] = to_email
            if REPLY_TO:
                msg["Reply-To"] = REPLY_TO
            msg["Subject"] = subject
            msg.set_content(body)

            smtp_conn.send_message(msg)
            rows[row_i]["status"] = "SENT"
            rows[row_i]["sent_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
            rows[row_i]["follow_up_stage"] = "0"
            sent_count += 1
            print(f"[{idx}] GÖNDERİLDİ -> {to_email}")
            time.sleep(45)
    finally:
        if smtp_conn is not None:
            smtp_conn.quit()

    if not DRY_RUN and sent_count > 0:
        with open(LEADS_FILE, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        print(f"\n{sent_count} mail gönderildi ve '{LEADS_FILE}' SENT olarak güncellendi.")


if __name__ == "__main__":
    run_sender()


