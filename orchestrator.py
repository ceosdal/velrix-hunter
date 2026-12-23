import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/9 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("2/9 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("3/9 YENI FIRMALARA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("4/9 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("5/9 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("6/9 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("7/9 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("8/9 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("9/9 GUNLUK YONETICI RAPORU", "daily_brief.py"),
]


def main():
    print(f"\n############################################################")
    print(f"  VELRIX HUNTER TURBO (9 ADIMLI OTONOM) - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"############################################################\n")
    for title, script in STEPS:
        print(f"\n--- {title} ({script}) ---")
        try:
            subprocess.run([sys.executable, script], check=False)
        except Exception as e:
            print(f"[HATA] {script} calistirilamadi: {e}")


if __name__ == "__main__":
    main()
