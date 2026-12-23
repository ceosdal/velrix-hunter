import csv
import os
import sys
from datetime import datetime

LEADS_FILE = "leads_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"


def main():
    if len(sys.argv) < 3:
        print("Kullanım: python mark_lead.py <email_veya_domain> <SENT|REPLIED|OPT_OUT> [not]")
        return

    target = sys.argv[1].strip().lower()
    new_status = sys.argv[2].strip().upper()
    note = sys.argv[3].strip() if len(sys.argv) > 3 else ""

    if new_status not in {"SENT", "REPLIED", "OPT_OUT"}:
        print("[HATA] Durum SENT, REPLIED veya OPT_OUT olmalı.")
        return

    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    for col in ("sent_at", "deal_stage", "notes"):
        if col not in fieldnames:
            fieldnames.append(col)

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    matched = 0

    for r in rows:
        email = (r.get("email_found") or "").strip().lower()
        domain = (r.get("domain") or "").strip().lower()
        if target in (email, domain):
            r["status"] = new_status
            if new_status == "SENT" and not r.get("sent_at"):
                r["sent_at"] = now_str
            if note:
                r["deal_stage"] = note
                r["notes"] = f"{(r.get('notes') or '').strip()} | {note}".strip(" |")
            matched += 1

    if matched == 0:
        print(f"[UYARI] '{target}' için eşleşen kayıt bulunamadı.")
        return

    with open(LEADS_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    if new_status == "OPT_OUT":
        existing = set()
        if os.path.exists(SUPPRESSION_FILE):
            with open(SUPPRESSION_FILE, "r", encoding="utf-8") as sf:
                existing = {line.strip().lower() for line in sf if line.strip()}
        if target not in existing:
            with open(SUPPRESSION_FILE, "a", encoding="utf-8") as sf:
                sf.write(f"{target}\n")

    print(f"[OK] {matched} kayıt '{new_status}' olarak güncellendi.")


if __name__ == "__main__":
    main()
