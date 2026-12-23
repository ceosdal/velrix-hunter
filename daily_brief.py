import csv
import os
from datetime import datetime

MATCHES_FILE = "matches_ready.csv"
BRIEF_FILE = "velrix_brief.txt"


def run_brief():
    if not os.path.exists(MATCHES_FILE):
        return
    with open(MATCHES_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    sent = [r for r in rows if (r.get("send_status") or "").upper() == "SENT"]
    pending = [r for r in rows if (r.get("send_status") or "").upper() != "SENT"]
    hot = [r for r in rows if (r.get("reply_status") or "").upper() == "RFQ_HOT"]
    replied = [r for r in rows if (r.get("reply_status") or "").upper() == "REPLIED"]
    optout = [r for r in rows if (r.get("reply_status") or "").upper() == "OPT_OUT"]
    bounced = [r for r in rows if (r.get("reply_status") or "").upper() == "BOUNCED"]

    lines = [
        f"=== VELRIX HUNTER RAPORU ({datetime.now().strftime('%Y-%m-%d %H:%M')}) ===",
        f"Toplam Hedef : {len(rows)} | Gonderilen: {len(sent)} | Bekleyen: {len(pending)}",
        f"SICAK RFQ    : {len(hot)} | Yanit: {len(replied)} | Opt-out/Bounce: {len(optout)}/{len(bounced)}",
    ]
    if hot:
        lines.append("HEMEN AKSIYON ALINACAK SICAK FIRSATLAR:")
        for r in hot:
            lines.append(f"  - {r['buyer_company']} ({r['buyer_email']}) -> NCNDA + 24s Benchmark!")

    text = "\n".join(lines)
    with open(BRIEF_FILE, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    run_brief()
