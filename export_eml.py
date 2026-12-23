import csv
import os
import re
from email.message import EmailMessage

LEADS_FILE = "leads_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"
OUTBOX_DIR = "outbox_eml"
SENDER_ADDR = "info@velrix-ai.com"

def load_suppression():
    if not os.path.exists(SUPPRESSION_FILE):
        return set()
    with open(SUPPRESSION_FILE, "r", encoding="utf-8") as f:
        return {line.strip().lower() for line in f if line.strip()}

def safe_name(text):
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", text)[:60]

def export_drafts():
    if not os.path.exists(LEADS_FILE):
        print(f"[HATA] '{LEADS_FILE}' bulunamadı.")
        return

    suppressed = load_suppression()
    os.makedirs(OUTBOX_DIR, exist_ok=True)

    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    count = 0
    for idx, r in enumerate(rows, start=1):
        if r.get("status") != "READY_TO_SEND":
            continue
        to_email = (r.get("email_found") or "").strip()
        if not to_email or to_email.lower() in suppressed:
            continue

        company = r.get("company") or r.get("domain") or f"lead_{idx}"
        subject = r.get("email_subject") or f"Velrix AI - {company}"
        body = r.get("email_body") or ""

        msg = EmailMessage()
        msg["From"] = f"Velrix AI <{SENDER_ADDR}>"
        msg["To"] = to_email
        msg["Reply-To"] = SENDER_ADDR
        msg["Subject"] = subject
        msg.set_content(body)

        filename = f"{idx:02d}_{safe_name(company)}_{safe_name(to_email)}.eml"
        path = os.path.join(OUTBOX_DIR, filename)
        with open(path, "wb") as out:
            out.write(bytes(msg))
        count += 1
        print(f"[TASLAK] {path}")

    print(f"\nToplam {count} ücretsiz .eml taslağı '{OUTBOX_DIR}' içine yazıldı.")

if __name__ == "__main__":
    export_drafts()
