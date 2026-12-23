import csv
import os
from datetime import datetime

PIPELINE_FILE = "velrix_pipeline.csv"
SUPPRESSION_FILE = "suppression_list.txt"

SAMPLE_LEADS = [
    {
        "company": "Bavaria Precision GmbH",
        "country": "Germany",
        "industry": "industrial valves & automation",
        "contact_name": "Procurement Team",
        "email": "procurement@example-bavaria.de",
        "signal_type": "Job Posting",
        "signal_detail": "Hiring a Strategic Buyer for CNC machined components in Munich",
        "cert_required": "ISO 9001",
    },
    {
        "company": "Nordic Electronics BV",
        "country": "Netherlands",
        "industry": "industrial IoT & control boards",
        "contact_name": "Supply Chain Manager",
        "email": "sourcing@example-nordic.nl",
        "signal_type": "Expansion",
        "signal_detail": "Scaling SMT/PCB assembly volume for Q1/Q2 hardware rollout",
        "cert_required": "ISO 9001",
    },
]


def load_suppression_list():
    if not os.path.exists(SUPPRESSION_FILE):
        return set()
    with open(SUPPRESSION_FILE, "r", encoding="utf-8") as f:
        return {line.strip().lower() for line in f if line.strip()}


def generate_email(lead):
    subject = f"{lead['cert_required']} CNC / PCB benchmark — re: {lead['company']}"
    body = f"""Hi {lead['contact_name']},

I noticed that {lead['company']} is currently {lead['signal_detail'].lower()} within {lead['industry']}.

At Velrix AI, we connect European industrial buyers directly with audited {lead['cert_required']} CNC machining and SMT/PCB assembly capacity in Türkiye (Kocaeli & Istanbul hub) under strict NCNDA and single-point coordination.

What we typically deliver:
- 20-30% cost advantage vs. Western EU suppliers
- Audited {lead['cert_required']} manufacturing network
- 24-hour initial quote & capacity benchmark

You can review our vetted process here: https://sourcing.velrix-ai.tech

If you have one active drawing or BOM you'd like to benchmark, simply reply to this email and we'll turn around an initial assessment within 24 hours.

Best regards,
İlkay Yıldız
Founder, Velrix AI

---
If you prefer not to receive sourcing updates from Velrix AI, simply reply with "stop" and we will remove your address immediately."""
    return subject, body


def run_engine():
    suppressed = load_suppression_list()
    file_exists = os.path.exists(PIPELINE_FILE)

    fieldnames = [
        "date_added",
        "company",
        "country",
        "industry",
        "email",
        "signal_type",
        "signal_detail",
        "email_subject",
        "email_body",
        "status",
    ]

    added = 0
    with open(PIPELINE_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()

        for lead in SAMPLE_LEADS:
            if lead["email"].lower() in suppressed:
                print(f"[ATLANDI - OPT-OUT] {lead['company']} ({lead['email']})")
                continue

            subject, body = generate_email(lead)
            writer.writerow(
                {
                    "date_added": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "company": lead["company"],
                    "country": lead["country"],
                    "industry": lead["industry"],
                    "email": lead["email"],
                    "signal_type": lead["signal_type"],
                    "signal_detail": lead["signal_detail"],
                    "email_subject": subject,
                    "email_body": body,
                    "status": "READY_TO_SEND",
                }
            )
            added += 1
            print(f"[HAZIR] {lead['company']} -> {subject}")

    print(f"\nTamamlandı! {added} adet firma '{PIPELINE_FILE}' tablosuna eklendi.")


if __name__ == "__main__":
    run_engine()
