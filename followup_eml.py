import csv
import os
import re
from datetime import datetime
from email.message import EmailMessage

LEADS_FILE = "leads_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"
OUTBOX_DIR = "outbox_followup_eml"
SENDER_ADDR = "info@velrix-ai.com"

DAY_1 = 3
DAY_2 = 7


def load_suppression():
    if not os.path.exists(SUPPRESSION_FILE):
        return set()
    with open(SUPPRESSION_FILE, "r", encoding="utf-8") as f:
        return {line.strip().lower() for line in f if line.strip()}


def safe_name(text):
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", text)[:60]


def parse_dt(val):
    if not val:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(val.strip(), fmt)
        except ValueError:
            continue
    return None


def build_followup_body(company, stage):
    if stage == 1:
        return (
            f"Merhaba / Hello {company} team,\n\n"
            "Just bumping the note below in case it landed in a busy queue. "
            "If engineering documentation, RFQ triage, or approval workflows are on your roadmap, "
            "happy to share a 2-minute technical overview.\n\n"
            "Best,\nIlkay Yildiz — Velrix AI\ninfo@velrix-ai.com"
        )
    return (
        f"Hello {company} team,\n\n"
        "Closing the loop on this thread — if now isn't the right window, no need to reply. "
        "Whenever you want to benchmark turnaround times with a brief NCNDA, I'm glad to help.\n\n"
        "Best,\nIlkay Yildiz — Velrix AI\ninfo@velrix-ai.com"
    )


def run_followup_eml():
    if not os.path.exists(LEADS_FILE):
        print(f"[HATA] '{LEADS_FILE}' bulunamadı.")
        return

    suppressed = load_suppression()
    os.makedirs(OUTBOX_DIR, exist_ok=True)

    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    for col in ("follow_up_stage", "last_followup_at"):
        if col not in fieldnames:
            fieldnames.append(col)

    now = datetime.now()
    created = 0
    changed = False

    for idx, r in enumerate(rows, start=1):
        status = (r.get("status") or "").strip()
        if status != "SENT":
            continue

        to_email = (r.get("email_found") or "").strip()
        domain = (r.get("domain") or "").strip().lower()
        if not to_email or to_email.lower() in suppressed or domain in suppressed:
            continue

        sent_dt = parse_dt(r.get("sent_at", ""))
        if not sent_dt:
            continue

        elapsed_days = (now - sent_dt).days
        stage = int((r.get("follow_up_stage") or "0").strip() or "0")

        target_stage = None
        if stage == 0 and elapsed_days >= DAY_1:
            target_stage = 1
        elif stage == 1 and elapsed_days >= DAY_2:
            target_stage = 2

        if not target_stage:
            continue

        company = (r.get("company") or domain or f"lead_{idx}").strip()
        base_subject = (r.get("email_subject") or f"Velrix AI - {company}").strip()
        subject = base_subject if base_subject.lower().startswith("re:") else f"Re: {base_subject}"
        body = build_followup_body(company, target_stage)

        msg = EmailMessage()
        msg["From"] = f"Velrix AI <{SENDER_ADDR}>"
        msg["To"] = to_email
        msg["Reply-To"] = SENDER_ADDR
        msg["Subject"] = subject
        msg.set_content(body)

        filename = f"d{target_stage}_{idx:02d}_{safe_name(company)}_{safe_name(to_email)}.eml"
        path = os.path.join(OUTBOX_DIR, filename)
        with open(path, "wb") as out:
            out.write(bytes(msg))

        rows[idx - 1]["follow_up_stage"] = str(target_stage)
        rows[idx - 1]["last_followup_at"] = now.strftime("%Y-%m-%d %H:%M")
        changed = True
        created += 1
        print(f"[TAKIP D{target_stage}] {path}")

    if changed:
        with open(LEADS_FILE, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print(f"\nToplam {created} takip .eml taslağı '{OUTBOX_DIR}' içine yazıldı.")


if __name__ == "__main__":
    run_followup_eml()
