from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/26 OTONOM ARASTIRMA MOTORU", "autonomous_research.py"),
    ("2/26 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("3/26 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("4/26 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("5/26 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("6/26 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("7/26 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("8/26 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("9/26 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("10/26 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("11/26 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("12/26 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("13/26 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("14/26 URETICI-ALICI MATCHER", "matcher.py"),
    ("15/26 DEMO VERI TALEP TASLAKLARI", "demo_data_request.py"),
    ("16/26 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("17/26 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("18/26 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("19/26 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/26 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/26 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/26 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("23/26 PRODUCT ÜRETIM MOTORU", "product_generator.py"),
    ("24/26 PRODUCT GELISTIRME MOTORU", "product_engine.py"),
    ("25/26 PRODUCT DEPLOYMENT MOTORU", "product_deployment_engine.py"),
    ("26/26 PRODUCT DASHBOARD", "product_dashboard.py"),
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
