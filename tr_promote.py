import csv
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime

IN_FILE = "tr_suppliers_clean.csv"
OUT_FILE = "suppliers.csv"

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
BAD_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")


def tr_to_ascii(text):
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return text.translate(tr_map).lower()


def guess_tr_domains(name):
    clean = tr_to_ascii(name)
    slug = re.sub(r"[^a-z0-9]", "", clean)
    dashed = re.sub(r"[^a-z0-9]+", "-", clean).strip("-")
    bases = [slug, dashed]
    out = []
    for b in dict.fromkeys(bases):
        if len(b) < 4:
            continue
        for t in (".com.tr", ".com", ".net"):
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
        if any(b in low for b in ("example.com", "sentry", "wixpress", "noreply", "no-reply")):
            continue
        if low not in found:
            found.append(low)
    return found


def find_tr_contact(name):
    for url in guess_tr_domains(name):
        html, final_url = fetch_html(url)
        if not html:
            continue
        emails = extract_emails(html)
        if not emails:
            for path in ("/iletisim", "/contact", "/tr/iletisim"):
                sub_html, _ = fetch_html(final_url.rstrip("/") + path, timeout=6)
                emails = extract_emails(sub_html)
                if emails:
                    break
        domain = urllib.parse.urlparse(final_url).netloc.replace("www.", "")
        if emails:
            return domain, emails[0]
        return domain, ""
    return "", ""


def load_existing():
    seen = set()
    if os.path.exists(OUT_FILE):
        with open(OUT_FILE, "r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                val = (r.get("email") or r.get("company") or "").strip().lower()
                if val:
                    seen.add(val)
    return seen


def run_tr_promote():
    if not os.path.exists(IN_FILE):
        print(f"[UYARI] {IN_FILE} bulunamadi.")
        return

    existing = load_existing()
    added = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    with open(IN_FILE, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            name = (row.get("candidate_name") or "").strip()
            if not name or len(name.split()) > 4:
                continue
            if name.lower() in existing:
                continue
            print(f"  TR Arastiriliyor: {name} ...")
            domain, email = find_tr_contact(name)
            if email and email.lower() not in existing:
                existing.add(email.lower())
                existing.add(name.lower())
                added.append({
                    "added_at": now,
                    "company": name,
                    "domain": domain,
                    "email": email,
                    "region": "Kocaeli/Istanbul",
                    "certifications": "TO_VERIFY",
                    "commission_pct": "8",
                    "status": "READY_TO_PARTNER",
                })
                print(f"    [BULUNDU] {domain} -> {email}")
            elif domain:
                print(f"    [DOMAIN VAR, MAIL YOK] {domain}")
            else:
                print("    [MANUEL KONTROL] Site bulunamadi.")

    file_exists = os.path.exists(OUT_FILE)
    if added:
        with open(OUT_FILE, "a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "added_at", "company", "domain", "email",
                    "region", "certifications", "commission_pct", "status",
                ],
            )
            if not file_exists:
                writer.writeheader()
            writer.writerows(added)

    print(f"\n=== TR PROMOTE OZET ({now}) ===")
    print(f"suppliers.csv dosyasina eklenen yeni TR uretici: {len(added)}")


if __name__ == "__main__":
    run_tr_promote()
