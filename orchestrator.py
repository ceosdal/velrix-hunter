from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/28 OTONOM ARASTIRMA MOTORU", "autonomous_research.py"),
    ("2/28 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("3/28 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("4/28 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("5/28 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("6/28 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("7/28 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("8/28 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("9/28 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("10/28 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("11/28 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("12/28 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("13/28 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("14/28 URETICI-ALICI MATCHER", "matcher.py"),
    ("15/28 DEMO VERI TALEP TASLAKLARI", "demo_data_request.py"),
    ("16/28 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("17/28 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("18/28 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("19/28 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/28 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/28 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/28 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("23/28 PRODUCT ÜRETIM MOTORU", "product_generator.py"),
    ("24/28 PRODUCT GELISTIRME MOTORU", "product_engine.py"),
    ("25/28 PRODUCT DEPLOYMENT MOTORU", "product_deployment_engine.py"),
    ("26/28 PRODUCT ACTION MOTORU", "product_action_engine.py"),
    ("27/28 PRODUCT AUTOSEND MOTORU", "product_autosend_engine.py"),
    ("28/28 PRODUCT DASHBOARD", "product_dashboard.py"),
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
