from __future__ import annotations

import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/22 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("2/22 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("3/22 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("4/22 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("5/22 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("6/22 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("7/22 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("8/22 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("9/22 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("10/22 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("11/22 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("12/22 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("13/22 URETICI-ALICI MATCHER", "matcher.py"),
    ("14/22 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("15/22 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("16/22 TAKIP TASLAGI URETICI", "followup_eml.py"),
    ("17/22 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("18/22 EVIDENCE SNAPSHOT", "evidence_snapshot.py"),
    ("19/22 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/22 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/22 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/22 OUTCOME ATTRIBUTION + DASHBOARD", "outcome_attribution.py"),
    ("22/22 PRODUCT DASHBOARD", "product_dashboard.py"),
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
