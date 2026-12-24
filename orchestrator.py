from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/27 OTONOM ARASTIRMA MOTORU", "autonomous_research.py"),
    ("2/27 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("3/27 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("4/27 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("5/27 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("6/27 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("7/27 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("8/27 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("9/27 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("10/27 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("11/27 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("12/27 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("13/27 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("14/27 URETICI-ALICI MATCHER", "matcher.py"),
    ("15/27 DEMO VERI TALEP TASLAKLARI", "demo_data_request.py"),
    ("16/27 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("17/27 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("18/27 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("19/27 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/27 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/27 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/27 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("23/27 PRODUCT ÜRETIM MOTORU", "product_generator.py"),
    ("24/27 PRODUCT GELISTIRME MOTORU", "product_engine.py"),
    ("25/27 PRODUCT DEPLOYMENT MOTORU", "product_deployment_engine.py"),
    ("26/27 PRODUCT ACTION MOTORU", "product_action_engine.py"),
    ("27/27 PRODUCT DASHBOARD", "product_dashboard.py"),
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
