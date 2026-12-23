import csv
import json
import os
from collections import Counter
from datetime import datetime

LEADS_FILE = "leads_ready.csv"
OUT_DIR = "evidence_exports"


def main():
    if not os.path.exists(LEADS_FILE):
        print(f"[HATA] '{LEADS_FILE}' bulunamadı.")
        return

    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    status_counts = Counter((r.get("status") or "UNKNOWN").strip() for r in rows)
    stage_counts = Counter((r.get("follow_up_stage") or "0").strip() for r in rows)

    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    out_path = os.path.join(OUT_DIR, f"velrix_evidence_{stamp}.json")

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_records": len(rows),
        "status_counts": dict(status_counts),
        "follow_up_stage_counts": dict(stage_counts),
        "outbox_eml_count": len(os.listdir("outbox_eml")) if os.path.exists("outbox_eml") else 0,
        "outbox_followup_eml_count": len(os.listdir("outbox_followup_eml")) if os.path.exists("outbox_followup_eml") else 0,
    }

    with open(out_path, "w", encoding="utf-8") as out:
        json.dump(payload, out, ensure_ascii=False, indent=2)

    print(f"[KANIT] {out_path}")
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
