import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/12 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("2/12 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("3/12 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("4/12 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("5/12 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("6/12 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("7/12 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("8/12 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("9/12 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("10/12 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("11/12 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("12/12 GUNLUK YONETICI RAPORU", "daily_brief.py"),
]


def main():
    print(f"\n############################################################")
    print(f"  VELRIX HUNTER TURBO (12 ADIMLI OTONOM) - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"############################################################\n")
    for title, script in STEPS:
        print(f"\n--- {title} ({script}) ---")
        try:
            subprocess.run([sys.executable, script], check=False)
        except Exception as e:
            print(f"[HATA] {script} calistirilamadi: {e}")


if __name__ == "__main__":
    main()
