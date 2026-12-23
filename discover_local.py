import csv
import os
import re
from datetime import datetime

LEADS_FILE = "leads_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"
CANDIDATES_FILE = "candidates_review.csv"

COMMON_PREFIXES = ["info", "contact", "sales", "engineering", "rfq", "procurement"]
FREE_OR_NOISE_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com"}


def load_suppression():
    if not os.path.exists(SUPPRESSION_FILE):
        return set()
    with open(SUPPRESSION_FILE, "r", encoding="utf-8") as f:
        return {line.strip().lower() for line in f if line.strip()}


def clean_domain(raw):
    d = (raw or "").strip().lower()
    d = re.sub(r"^https?://", "", d).split("/")[0]
    return d.removeprefix("www.")


def run_discover():
    if not os.path.exists(LEADS_FILE):
        print(f"[HATA] '{LEADS_FILE}' bulunamadı.")
        return

    suppressed = load_suppression()
    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    existing_emails = {
        (r.get("email_found") or "").strip().lower()
        for r in rows
        if (r.get("email_found") or "").strip()
    }

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    candidates = []

    for r in rows:
        status = (r.get("status") or "").strip().upper()
        if status != "NEEDS_MANUAL_LOOKUP":
            continue

        domain = clean_domain(r.get("domain") or r.get("website") or "")
        company = (r.get("company") or domain).strip()

        if not domain or domain in suppressed or domain in FREE_OR_NOISE_DOMAINS:
            continue

        matched_existing = next((e for e in existing_emails if e.endswith(f"@{domain}")), "")
        if matched_existing and matched_existing not in suppressed:
            candidates.append({
                "company": company,
                "domain": domain,
                "candidate_email": matched_existing,
                "match_type": "EXACT_DOMAIN_MATCH",
                "confidence": "HIGH",
                "discovered_at": now_str,
            })
            continue

        for prefix in COMMON_PREFIXES:
            addr = f"{prefix}@{domain}"
            if addr in suppressed:
                continue
            candidates.append({
                "company": company,
                "domain": domain,
                "candidate_email": addr,
                "match_type": "ROLE_PATTERN_HEURISTIC",
                "confidence": "LOW_VERIFY_REQUIRED",
                "discovered_at": now_str,
            })

    fieldnames = [
        "company",
        "domain",
        "candidate_email",
        "match_type",
        "confidence",
        "discovered_at",
    ]
    with open(CANDIDATES_FILE, "w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(candidates)

    print(f"[KEŞİF] {len(candidates)} aday satır '{CANDIDATES_FILE}' içine yazıldı.")


if __name__ == "__main__":
    run_discover()
