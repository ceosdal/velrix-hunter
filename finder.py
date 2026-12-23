import csv
import os
import re
import time
from datetime import datetime
import requests
from bs4 import BeautifulSoup

INPUT_FILE = "signals_qualified.csv"
OUTPUT_FILE = "leads_ready.csv"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
CONTACT_PATHS = [
    "", "/contact", "/kontakt", "/impressum", "/about",
    "/about-us", "/en/contact", "/legal", "/company"
]


def normalize_root_domain(domain):
    d = domain.lower().replace("www.", "")
    if "jobs.personio." in d:
        return f"{d.split('.')[0]}.com"
    if d.startswith(("en.", "de.", "fr.", "nl.", "uk.")):
        parts = d.split(".")
        if len(parts) > 2:
            return ".".join(parts[1:])
    return d


def is_valid_email(addr):
    low = addr.lower()
    if any(low.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif", ".css", ".js")):
        return False
    if any(skip in low for skip in ("noreply", "no-reply", "sentry", "example", "wixpress", "cookiebot")):
        return False
    return True


def find_public_emails(root_domain):
    found = set()
    for path in CONTACT_PATHS:
        url = f"https://{root_domain}{path}"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=8, allow_redirects=True)
            if resp.status_code != 200:
                continue
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.select("a[href^='mailto:']"):
                href = a.get("href", "")
                addr = href.replace("mailto:", "").split("?")[0].strip()
                if EMAIL_REGEX.fullmatch(addr) and is_valid_email(addr):
                    found.add(addr.lower())
            for m in EMAIL_REGEX.findall(soup.get_text(" ", strip=True)):
                if is_valid_email(m):
                    found.add(m.lower())
            if found:
                break
        except Exception:
            continue
    return sorted(found)


def pick_best_email(emails):
    priority = ("procurement", "purchasing", "sourcing", "supply", "einkauf", "contact", "info", "sales")
    for p in priority:
        for e in emails:
            if e.startswith(p):
                return e
    return emails[0] if emails else ""


def run_finder():
    if not os.path.exists(INPUT_FILE):
        print(f"[HATA] '{INPUT_FILE}' bulunamadı.")
        return

    existing_by_domain = {}
    if os.path.exists(OUTPUT_FILE):
        with open(OUTPUT_FILE, "r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                d = (r.get("domain") or "").strip().lower()
                if d:
                    existing_by_domain[d] = r

    with open(INPUT_FILE, "r", encoding="utf-8", newline="") as f:
        qualified_rows = list(csv.DictReader(f))

    checked_new = 0
    for row in qualified_rows:
        root_domain = normalize_root_domain(row.get("domain", ""))
        if not root_domain:
            continue

        prev = existing_by_domain.get(root_domain)
        if prev and prev.get("status") == "SENT":
            continue
        if prev and prev.get("email_found"):
            continue

        print(f"[ARANIYOR] {row.get('company_guess')} -> https://{root_domain} ...")
        emails = find_public_emails(root_domain)
        best_email = pick_best_email(emails)

        if best_email:
            print(f"  + BULUNDU: {best_email} (toplam {len(emails)})")
            status = "READY_TO_SEND"
        else:
            print("  - Kamuya açık mail bulunamadı")
            status = "NEEDS_MANUAL_LOOKUP"

        existing_by_domain[root_domain] = {
            "date_checked": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "company": row.get("company_guess", ""),
            "domain": root_domain,
            "country": row.get("country", ""),
            "signal_title": row.get("signal_title", ""),
            "source_url": row.get("source_url", ""),
            "email_found": best_email,
            "all_emails": ", ".join(emails),
            "email_subject": row.get("email_subject", ""),
            "email_body": row.get("email_body", ""),
            "status": status,
            "sent_at": prev.get("sent_at", "") if prev else "",
            "follow_up_stage": prev.get("follow_up_stage", "") if prev else "",
        }
        checked_new += 1
        time.sleep(1)

    fieldnames = [
        "date_checked", "company", "domain", "country", "signal_title",
        "source_url", "email_found", "all_emails", "email_subject",
        "email_body", "status", "sent_at", "follow_up_stage",
    ]
    rows_out = list(existing_by_domain.values())
    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows_out)

    found_count = sum(1 for r in rows_out if r.get("email_found"))
    print(f"\nTamamlandı! {checked_new} yeni kontrol yapıldı; toplam {found_count}/{len(rows_out)} firmada mail var.")


if __name__ == "__main__":
    run_finder()
