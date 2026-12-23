import csv
import os
import sys
from datetime import datetime

SUPPLIERS_FILE = "suppliers.csv"
FIELDNAMES = [
    "added_at", "company", "domain", "email",
    "region", "certifications", "commission_pct", "status",
    "partner_send_status", "partner_sent_at",
]


def add_supplier(company, domain, email, region="Kocaeli/Istanbul", certs="ISO 9001", commission="8"):
    exists = os.path.exists(SUPPLIERS_FILE)
    rows = []
    if exists:
        with open(SUPPLIERS_FILE, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            for r in rows:
                if (r.get("email") or "").strip().lower() == email.strip().lower():
                    print(f"[ATLANDI] {email} zaten suppliers.csv icinde var.")
                    return

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    new_row = {
        "added_at": now,
        "company": company.strip(),
        "domain": domain.strip(),
        "email": email.strip(),
        "region": region.strip(),
        "certifications": certs.strip(),
        "commission_pct": str(commission).strip(),
        "status": "READY_TO_PARTNER",
        "partner_send_status": "",
        "partner_sent_at": "",
    }
    rows.append(new_row)

    with open(SUPPLIERS_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"[EKLENDI] {company} ({email}) -> Bir sonraki bulut dongusunde otomatik ortaklik maili gidecek.")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Kullanim: python tr_manual_add.py \"Firma Adi\" \"domain.com\" \"mail@domain.com\" [\"Sertifikalar\"] [Komisyon%]")
        sys.exit(1)
    comp = sys.argv[1]
    dom = sys.argv[2]
    em = sys.argv[3]
    certs = sys.argv[4] if len(sys.argv) > 4 else "ISO 9001"
    comm = sys.argv[5] if len(sys.argv) > 5 else "8"
    add_supplier(comp, dom, em, certs=certs, commission=comm)
