import csv
import os

def count_rows(path):
    if not os.path.exists(path):
        return 0
    with open(path, "r", encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.DictReader(f))

def main():
    signals = count_rows("signals_found.csv")
    qualified = count_rows("signals_qualified.csv")
    leads = []
    if os.path.exists("leads_ready.csv"):
        with open("leads_ready.csv", "r", encoding="utf-8", newline="") as f:
            leads = list(csv.DictReader(f))

    with_email = sum(1 for r in leads if r.get("email_found"))
    ready = sum(1 for r in leads if r.get("status") == "READY_TO_SEND")
    sent = sum(1 for r in leads if r.get("status") == "SENT")
    manual = sum(1 for r in leads if r.get("status") == "NEEDS_MANUAL_LOOKUP")

    print("=== VELRIX AI TRAKSİYON RAPORU ===")
    print(f"Ham sinyal (signals_found.csv)      : {signals}")
    print(f"Nitelikli firma (qualified)         : {qualified}")
    print(f"Kurumsal mail bulunan               : {with_email}")
    print(f"Gönderime hazır (READY_TO_SEND)     : {ready}")
    print(f"Gönderilen (SENT)                   : {sent}")
    print(f"Manuel/LinkedIn bakılacak           : {manual}")

if __name__ == "__main__":
    main()
