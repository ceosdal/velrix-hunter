import csv
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime

CANDIDATES_FILE = "intel_candidates.csv"
LEADS_FILE = "leads_ready.csv"

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
BAD_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")


def guess_domains(company):
    slug = re.sub(r"[^a-z0-9]", "", company.lower())
    dashed = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")
    bases = [slug, dashed]
    if "&" in company:
        bases.append(re.sub(r"[^a-z0-9]", "", company.lower().replace("&", "and")))
    tlds = (".co.uk", ".com", ".de", ".se", ".fr", ".nl")
    out = []
    for b in dict.fromkeys(bases):
        if len(b) < 3:
            continue
        for t in tlds:
            out.append(f"https://www.{b}{t}")
    return out


def fetch_html(url, timeout=8):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" in ctype or not ctype:
                return resp.read().decode("utf-8", errors="ignore"), resp.geturl()
    except Exception:
        return "", ""
    return "", ""


def extract_emails(html):
    found = []
    for em in EMAIL_RE.findall(html or ""):
        low = em.lower()
        if any(low.endswith(x) for x in BAD_EXT):
            continue
        if any(b in low for b in ("example.com", "sentry", "wixpress", "noreply", "no-reply", "privacy@", "gdpr@")):
            continue
        if low not in found:
            found.append(low)
    return found


def find_site_and_email(company):
    for url in guess_domains(company):
        html, final_url = fetch_html(url)
        if not html:
            continue
        emails = extract_emails(html)
        if not emails:
            for path in ("/contact", "/contact-us", "/en/contact"):
                sub_html, _ = fetch_html(final_url.rstrip("/") + path, timeout=6)
                emails = extract_emails(sub_html)
                if emails:
                    break
        if emails:
            domain = urllib.parse.urlparse(final_url).netloc.replace("www.", "")
            return domain, final_url, emails[0]
        domain = urllib.parse.urlparse(final_url).netloc.replace("www.", "")
        return domain, final_url, ""
    return "", "", ""


def run_promote():
    if not os.path.exists(CANDIDATES_FILE):
        print("[UYARI] intel_candidates.csv bulunamadi.")
        return

    with open(CANDIDATES_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
        fieldnames = list(rows[0].keys()) if rows else []

    lead_exists = os.path.exists(LEADS_FILE)
    lead_fields = []
    if lead_exists:
        with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            lead_fields = list(reader.fieldnames or [])

    if not lead_fields:
        lead_fields = ["company", "domain", "email", "source_url", "country", "signal"]

    promoted = 0
    new_leads = []

    for r in rows:
        if r.get("status") != "NEEDS_DOMAIN":
            continue
        comp = r.get("company", "").strip()
        print(f"  Arastiriliyor: {comp} ...")
        domain, final_url, email = find_site_and_email(comp)
        if email:
            r["status"] = f"PROMOTED:{email}"
            lead_row = {k: "" for k in lead_fields}
            if "company" in lead_row:
                lead_row["company"] = comp
            if "domain" in lead_row:
                lead_row["domain"] = domain
            if "email" in lead_row:
                lead_row["email"] = email
            if "source_url" in lead_row:
                lead_row["source_url"] = final_url
            if "signal" in lead_row:
                lead_row["signal"] = r.get("signal_title", "")
            new_leads.append(lead_row)
            promoted += 1
            print(f"    [BULUNDU] {domain} -> {email}")
        elif domain:
            r["status"] = f"DOMAIN_ONLY:{domain}"
            print(f"    [DOMAIN VAR, MAIL YOK] {domain}")
        else:
            r["status"] = "MANUAL_CHECK"
            print(f"    [MANUEL KONTROL] Site bulunamadi.")

    with open(CANDIDATES_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    if new_leads:
        with open(LEADS_FILE, "a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=lead_fields)
            if not lead_exists:
                writer.writeheader()
            writer.writerows(new_leads)

    print(f"\n=== PROMOTE OZET ({datetime.now().strftime('%Y-%m-%d %H:%M')}) ===")
    print(f"leads_ready.csv dosyasina eklenen yeni hazir musteri: {promoted}")


if __name__ == "__main__":
    run_promote()
