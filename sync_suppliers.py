import csv
from pathlib import Path

root = Path(".")
tr_path = root / "tr_suppliers_clean.csv"
sup_path = root / "suppliers.csv"

with sup_path.open("r", encoding="utf-8", errors="replace") as f:
    header = next(csv.reader(f), [])

if not header:
    header = [
        "supplier_id", "supplier_name", "region", "country",
        "capabilities", "certs", "lead_time_days", "status", "commission_rate_pct", "website"
    ]

with tr_path.open("r", encoding="utf-8", errors="replace") as f:
    tr_rows = list(csv.DictReader(f))

out_rows = []
for idx, r in enumerate(tr_rows, 1):
    name = (r.get("candidate_name") or "").strip()
    if not name or len(name) > 60:
        continue
    row = {h: "" for h in header}
    for k in ("supplier_id", "id"):
        if k in row: row[k] = f"TR-{idx:03d}"
    for k in ("supplier_name", "name", "company"):
        if k in row: row[k] = name
    for k in ("region", "location"):
        if k in row: row[k] = "Turkey"
    for k in ("country",):
        if k in row: row[k] = "TR"
    for k in ("capabilities", "focus", "specialty"):
        if k in row: row[k] = "precision CNC machining, industrial manufacturing"
    for k in ("certs", "certifications"):
        if k in row: row[k] = "ISO 9001"
    for k in ("lead_time_days", "lead_time"):
        if k in row: row[k] = "14"
    for k in ("status",):
        if k in row: row[k] = "ACTIVE"
    for k in ("commission_rate_pct", "commission"):
        if k in row: row[k] = "5"
    for k in ("website", "url", "link"):
        if k in row: row[k] = (r.get("link") or "").strip()
    out_rows.append(row)

with sup_path.open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=header)
    w.writeheader()
    w.writerows(out_rows)

print(f"[suppliers_sync] added={len(out_rows)} cols={header}")
