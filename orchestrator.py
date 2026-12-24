from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/32 OTONOM ARASTIRMA MOTORU", "autonomous_research.py"),
    ("2/32 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("3/32 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("4/32 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("5/32 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("6/32 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("7/32 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("8/32 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("9/32 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("10/32 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("11/32 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("12/32 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("13/32 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("14/32 URETICI-ALICI MATCHER", "matcher.py"),
    ("15/32 DEMO VERI TALEP TASLAKLARI", "demo_data_request.py"),
    ("16/32 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("17/32 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("18/32 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("19/32 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/32 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/32 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/32 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("23/32 PRODUCT ÜRETIM MOTORU", "product_generator.py"),
    ("24/32 PRODUCT GELISTIRME MOTORU", "product_engine.py"),
    ("25/32 PRODUCT DEPLOYMENT MOTORU", "product_deployment_engine.py"),
    ("26/32 PRODUCT ACTION MOTORU", "product_action_engine.py"),
    ("27/32 PRODUCT AUTOSEND MOTORU", "product_autosend_engine.py"),
    ("28/32 PRODUCT REPLY LOOP MOTORU", "product_reply_loop_engine.py"),
    ("29/32 ACCOUNT MEMORY ENGINE", "account_memory_engine.py"),
    ("30/32 OBJECTION LEARNING ENGINE", "objection_learning_engine.py"),
    ("31/32 QUALITY GATE ENGINE", "quality_gate_engine.py"),
    ("32/32 PRODUCT DASHBOARD", "product_dashboard.py"),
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
