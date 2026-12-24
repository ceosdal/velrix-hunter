from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/23 OTONOM ARASTIRMA MOTORU", "autonomous_research.py"),
    ("2/23 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("3/23 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("4/23 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("5/23 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("6/23 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("7/23 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("8/23 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("9/23 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("10/23 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("11/23 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("12/23 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("13/23 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("14/23 URETICI-ALICI MATCHER", "matcher.py"),
    ("15/23 DEMO VERI TALEP TASLAKLARI", "demo_data_request.py"),
    ("16/23 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("17/23 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("18/23 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("19/23 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/23 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/23 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/23 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("23/23 PRODUCT DASHBOARD", "product_dashboard.py"),
]


def main() -> None:
    print(f"\n############################################################")
    print(f"  VELRIX HUNTER TURBO ({len(STEPS)} ADIMLI OTONOM) - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"############################################################\n")
    for title, script in STEPS:
        print(f"\n--- {title} ({script}) ---")
        try:
            subprocess.run([sys.executable, script], check=False)
        except Exception as exc:
            print(f"[HATA] {script} calistirilamadi: {exc}")


if __name__ == "__main__":
    main()
