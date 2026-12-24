from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/21 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("2/21 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("3/21 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("4/21 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("5/21 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("6/21 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("7/21 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("8/21 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("9/21 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("10/21 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("11/21 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("12/21 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("13/21 URETICI-ALICI MATCHER", "matcher.py"),
    ("14/21 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("15/21 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("16/21 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("17/21 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("18/21 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("19/21 TELEMETRY BUS", "telemetry_bus.py"),
    ("20/21 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("21/21 PRODUCT DASHBOARD", "product_dashboard.py"),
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
