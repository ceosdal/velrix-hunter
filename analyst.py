import csv
import os
import urllib.parse
from datetime import datetime

INPUT_FILE = "signals_found.csv"
OUTPUT_FILE = "signals_qualified.csv"

NOISE_DOMAINS = {
    "indeed", "stepstone", "linkedin", "glassdoor", "tradewheel",
    "arbeitsagentur", "xing", "monster", "werk", "subunternehmer",
    "englishjobs", "jobsora", "jooble", "simplyhired", "ziprecruiter",
    "prnewswire", "mtdcnc", "reuters", "bloomberg", "thomasnet",
    "europages", "kompass", "wlw.de", "kununu"
}


def extract_domain(url):
    try:
        domain = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
        return domain
    except Exception:
        return ""


def is_clean_lead(title, url):
    domain = extract_domain(url)
    if not domain:
        return False
    low_title = title.lower()
    for noise in NOISE_DOMAINS:
        if noise in domain or noise in low_title:
            return False
    return True


def build_email(company_guess, country, title, url):
    subject = f"ISO 9001 CNC / PCB benchmark — re: {company_guess}"
    body = f"""Hi {company_guess} Procurement Team,

I noticed your recent update regarding "{title}" in {country}.

At Velrix AI, we connect European industrial teams directly with audited ISO 9001 CNC machining and SMT/PCB assembly capacity in Türkiye (Kocaeli & Istanbul hub) under strict NCNDA and single-point coordination.

What we typically deliver:
- 20-30% cost advantage vs. Western EU suppliers
- Audited ISO 9001 manufacturing network
- 24-hour initial quote & capacity benchmark

You can review our vetted process here: https://sourcing.velrix-ai.tech

If you have one active drawing or BOM you'd like to benchmark, simply reply to this email and we'll turn around an initial assessment within 24 hours.

Best regards,
İlkay Yıldız
Founder, Velrix AI

---
Source reference: {url}
If you prefer not to receive sourcing updates from Velrix AI, reply with "stop" and we will remove your address immediately."""
    return subject, body


def run_analyst():
    if not os.path.exists(INPUT_FILE):
        print(f"[HATA] '{INPUT_FILE}' bulunamadı.")
        return

    existing_rows = []
    seen_domains = set()
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                existing_rows.append(r)
                d = (r.get("domain") or "").strip().lower()
                if d:
                    seen_domains.add(d)

    added = 0
    with open(INPUT_FILE, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            title = (row.get("title") or "").strip()
            url = (row.get("source_url") or "").strip()
            if not is_clean_lead(title, url):
                continue

            domain = extract_domain(url)
            if domain in seen_domains:
                continue
            seen_domains.add(domain)

            company_guess = domain.split(".")[0].capitalize()
            subject, body = build_email(company_guess, row.get("country", "Europe"), title, url)
            existing_rows.append({
                "date_qualified": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "company_guess": company_guess,
                "domain": domain,
                "country": row.get("country", ""),
                "signal_type": row.get("signal_type", ""),
                "signal_title": title,
                "source_url": url,
                "email_subject": subject,
                "email_body": body,
                "status": "QUALIFIED_READY",
            })
            added += 1

    fieldnames = [
        "date_qualified", "company_guess", "domain", "country",
        "signal_type", "signal_title", "source_url", "email_subject",
        "email_body", "status",
    ]
    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(existing_rows)

    print(f"Tamamlandı! +{added} yeni nitelikli firma eklendi (toplam: {len(existing_rows)}).")


if __name__ == "__main__":
    run_analyst()
