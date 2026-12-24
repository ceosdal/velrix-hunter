from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/29 OTONOM ARASTIRMA MOTORU", "autonomous_research.py"),
    ("2/29 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("3/29 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("4/29 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("5/29 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("6/29 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("7/29 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("8/29 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("9/29 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("10/29 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("11/29 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("12/29 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("13/29 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("14/29 URETICI-ALICI MATCHER", "matcher.py"),
    ("15/29 DEMO VERI TALEP TASLAKLARI", "demo_data_request.py"),
    ("16/29 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("17/29 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("18/29 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("19/29 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/29 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/29 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/29 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("23/29 PRODUCT ÜRETIM MOTORU", "product_generator.py"),
    ("24/29 PRODUCT GELISTIRME MOTORU", "product_engine.py"),
    ("25/29 PRODUCT DEPLOYMENT MOTORU", "product_deployment_engine.py"),
    ("26/29 PRODUCT ACTION MOTORU", "product_action_engine.py"),
    ("27/29 PRODUCT AUTOSEND MOTORU", "product_autosend_engine.py"),
    ("28/29 PRODUCT REPLY LOOP MOTORU", "product_reply_loop_engine.py"),
    ("29/29 PRODUCT DASHBOARD", "product_dashboard.py"),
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
