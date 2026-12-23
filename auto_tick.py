import csv
import json
import os
import shutil
from collections import Counter
from datetime import datetime
import followup_eml

LEADS_FILE = "leads_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"
OUTBOX_DIR = "outbox_eml"
ARCHIVE_DIR = "outbox_sent_archive"
EVIDENCE_DIR = "evidence_exports"
LOG_FILE = "scheduler_run.log"


def archive_sent_drafts():
    if not os.path.exists(LEADS_FILE) or not os.path.exists(OUTBOX_DIR):
        return 0
    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    sent_tokens = set()
    for r in rows:
        if (r.get("status") or "").strip().upper() in {"SENT", "REPLIED", "OPT_OUT"}:
            email = (r.get("email_found") or "").strip().lower()
            domain = (r.get("domain") or "").strip().lower()
            if email:
                sent_tokens.add(email.replace("@", "_")); sent_tokens.add(email.replace("@", "_").replace(".", "_"))
            if domain:
                sent_tokens.add(domain.replace(".", "_"))

    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    moved = 0
    for name in os.listdir(OUTBOX_DIR):
        if not name.lower().endswith(".eml"):
            continue
        low = name.lower()
        if any(tok and tok in low for tok in sent_tokens):
            shutil.move(os.path.join(OUTBOX_DIR, name), os.path.join(ARCHIVE_DIR, name))
            moved += 1
    return moved


def write_evidence():
    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    status_counts = Counter((r.get("status") or "UNKNOWN").strip() for r in rows)
    stage_counts = Counter((r.get("follow_up_stage") or "0").strip() for r in rows)

    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    out_path = os.path.join(EVIDENCE_DIR, f"velrix_evidence_{stamp}.json")
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_records": len(rows),
        "status_counts": dict(status_counts),
        "follow_up_stage_counts": dict(stage_counts),
        "outbox_eml_count": len(os.listdir(OUTBOX_DIR)) if os.path.exists(OUTBOX_DIR) else 0,
        "outbox_followup_eml_count": len(os.listdir("outbox_followup_eml")) if os.path.exists("outbox_followup_eml") else 0,
    }
    with open(out_path, "w", encoding="utf-8") as out:
        json.dump(payload, out, ensure_ascii=False, indent=2)
    return out_path


def main():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    moved = archive_sent_drafts()
    followup_eml.run_followup_eml()
    ev_path = write_evidence()
    line = f"[{now_str}] OK | archived={moved} | evidence={ev_path}\n"
    with open(LOG_FILE, "a", encoding="utf-8") as lf:
        lf.write(line)
    print(line.strip())


if __name__ == "__main__":
    main()

