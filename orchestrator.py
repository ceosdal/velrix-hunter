from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/16 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("2/16 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("3/16 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("4/16 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("5/16 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("6/16 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("7/16 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("8/16 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("9/16 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("10/16 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("11/16 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("12/16 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("13/16 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("14/16 TELEMETRY BUS", "telemetry_bus.py"),
    ("15/16 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("16/16 PRODUCT DASHBOARD", "product_dashboard.py"),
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
