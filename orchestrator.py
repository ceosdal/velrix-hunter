from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/25 OTONOM ARASTIRMA MOTORU", "autonomous_research.py"),
    ("2/25 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("3/25 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("4/25 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("5/25 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("6/25 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("7/25 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("8/25 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("9/25 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("10/25 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("11/25 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("12/25 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("13/25 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("14/25 URETICI-ALICI MATCHER", "matcher.py"),
    ("15/25 DEMO VERI TALEP TASLAKLARI", "demo_data_request.py"),
    ("16/25 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("17/25 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("18/25 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("19/25 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/25 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/25 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/25 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("23/25 PRODUCT ÜRETIM MOTORU", "product_generator.py"),
    ("24/25 PRODUCT GELISTIRME MOTORU", "product_engine.py"),
    ("25/25 PRODUCT DASHBOARD", "product_dashboard.py"),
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
