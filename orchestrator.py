import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/11 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("2/11 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("3/11 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("4/11 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("5/11 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("6/11 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("7/11 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("8/11 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("9/11 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("10/11 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("11/11 GUNLUK YONETICI RAPORU", "daily_brief.py"),
]


def main():
    print(f"\n############################################################")
    print(f"  VELRIX HUNTER TURBO (11 ADIMLI OTONOM) - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"############################################################\n")
    for title, script in STEPS:
        print(f"\n--- {title} ({script}) ---")
        try:
            subprocess.run([sys.executable, script], check=False)
        except Exception as e:
            print(f"[HATA] {script} calistirilamadi: {e}")


if __name__ == "__main__":
    main()
