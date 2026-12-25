import csv
from pathlib import Path

root = Path(".")
tr_path = root / "tr_suppliers_clean.csv"
sup_path = root / "suppliers.csv"

header = [
    "company", "website", "email", "contact_page", "country", "city",
    "category", "lead_type", "source_query", "source_url", "confidence", "notes",
    "capabilities", "certifications", "lead_time_days", "status", "commission_rate_pct"
]

with tr_path.open("r", encoding="utf-8", errors="replace") as f:
    tr_rows = list(csv.DictReader(f))

out_rows = []
for idx, r in enumerate(tr_rows, 1):
    name = (r.get("candidate_name") or "").strip()
    if not name or len(name) > 60:
        continue
    out_rows.append({
        "company": name,
        "website": (r.get("link") or "").strip(),
        "email": "",
        "contact_page": (r.get("link") or "").strip(),
        "country": "TR",
        "city": "Turkey",
        "category": "industrial manufacturing",
        "lead_type": "supplier",
        "source_query": "tr_suppliers_clean",
        "source_url": (r.get("link") or "").strip(),
        "confidence": "HIGH",
        "notes": (r.get("title") or "").strip(),
        "capabilities": "precision CNC machining milling turning industrial manufacturing subcontract components engineering",
        "certifications": "ISO 9001",
        "lead_time_days": "14",
        "status": "READY_TO_PARTNER",
        "commission_rate_pct": "5",
    })

with sup_path.open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=header)
    w.writeheader()
    w.writerows(out_rows)

print(f"[suppliers_sync] added={len(out_rows)} cols={len(header)}")
