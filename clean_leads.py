import csv
import os

LEADS_FILE = "leads_ready.csv"
BLOCK_DOMAINS = {
    "go4worldbusiness.com",
    "pcbassemblage.com",
    "wellpcb.net",
    "tshspices.com",
    "bing.com",
    "pcbdirectory.com",
    "pcblib.org",
    "academicjobs.com",
    "prnewswire.com",
    "mtdcnc.com",
}
BLOCK_EMAIL_SUBSTRINGS = ("tshspices", "wellpcb", "amawood")

def main():
    if not os.path.exists(LEADS_FILE):
        print("leads_ready.csv bulunamadı.")
        return

    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    blocked = 0
    ready_clean = []
    for r in rows:
        dom = (r.get("domain") or "").strip().lower()
        email = (r.get("email_found") or "").strip().lower()
        if dom in BLOCK_DOMAINS or any(s in email for s in BLOCK_EMAIL_SUBSTRINGS if email):
            if r.get("status") != "SENT":
                r["status"] = "FILTERED_NOISE"
                blocked += 1
        elif r.get("status") == "READY_TO_SEND" and email:
            ready_clean.append((r.get("company"), r.get("country"), email))

    with open(LEADS_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Temizlik bitti: {blocked} gürültülü kayıt elendi. Temiz READY_TO_SEND: {len(ready_clean)}")
    for comp, country, email in ready_clean:
        print(f"  + [{country}] {comp} -> {email}")

if __name__ == "__main__":
    main()
