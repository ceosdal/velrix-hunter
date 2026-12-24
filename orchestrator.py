from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/13 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("2/13 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("3/13 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("4/13 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("5/13 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("6/13 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("7/13 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("8/13 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("9/13 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("10/13 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("11/13 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("12/13 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("13/13 VELRIX SELF-IMPROVER", "product_improver.py"),
]


def main():
    print(f"\n############################################################")
    print(f"  VELRIX HUNTER TURBO ({len(STEPS)} ADIMLI OTONOM) - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"############################################################\n")
    for title, script in STEPS:
        print(f"\n--- {title} ({script}) ---")
        try:
            subprocess.run([sys.executable, script], check=False)
        except Exception as e:
            print(f"[HATA] {script} calistirilamadi: {e}")


if __name__ == "__main__":
    main()
