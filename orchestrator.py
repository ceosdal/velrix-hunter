from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime

STEPS = [
    ("1/33 OTONOM ARASTIRMA MOTORU", "autonomous_research.py"),
    ("2/33 AVRUPA CANLI ISTIHBARAT TARAMASI", "intel_hub.py"),
    ("3/33 ISTIHBARATTAN AVRUPA FIRMA AYIKLAMA", "intel_to_leads.py"),
    ("4/33 YENI AVRUPA FIRMALARINA DOMAIN/MAIL BULMA", "promote_intel.py"),
    ("5/33 TURKIYE (KOCAELI/IST) URETICI AVCISI", "tr_supplier_hunter.py"),
    ("6/33 TR URETICI GURULTU FILTRESI", "tr_filter.py"),
    ("7/33 TR URETICI MAIL BULUCU", "tr_promote.py"),
    ("8/33 TR URETICI ORTAKLIK OUTREACH", "tr_partner_outreach.py"),
    ("9/33 GELEN KUTUSU & SICAK RFQ YAKALAYICI", "reply_watcher.py"),
    ("10/33 ANLIK HOT LEAD ALARMI & NCNDA TASLAGI", "hot_lead_alert.py"),
    ("11/33 TEMIZLIK & GURULTU ELIMINE", "clean_leads.py"),
    ("12/33 MANUEL MAIL KEŞFI", "discover_local.py"),
    ("13/33 KAMUYA ACIK MAIL FINDER", "finder.py"),
    ("14/33 URETICI-ALICI MATCHER", "matcher.py"),
    ("15/33 DEMO VERI TALEP TASLAKLARI", "demo_data_request.py"),
    ("16/33 GUVENLI GONDERIM MOTORU", "sender_v2.py"),
    ("17/33 TAKIP KONTROLU (3./7. GUN)", "followup.py"),
    ("18/33 KANIT & ARSIV KAYITLARI", "auto_tick.py"),
    ("19/33 GUNLUK YONETICI RAPORU", "daily_brief.py"),
    ("20/33 VELRIX SELF-IMPROVER", "product_improver.py"),
    ("21/33 TELEMETRY BUS", "telemetry_bus.py"),
    ("22/33 OUTCOME ATTRIBUTION", "outcome_attribution.py"),
    ("23/33 PRODUCT ÜRETIM MOTORU", "product_generator.py"),
    ("24/33 PRODUCT GELISTIRME MOTORU", "product_engine.py"),
    ("25/33 PRODUCT DEPLOYMENT MOTORU", "product_deployment_engine.py"),
    ("26/33 PRODUCT ACTION MOTORU", "product_action_engine.py"),
    ("27/33 PRODUCT AUTOSEND MOTORU", "product_autosend_engine.py"),
    ("28/33 PRODUCT REPLY LOOP MOTORU", "product_reply_loop_engine.py"),
    ("29/33 ACCOUNT MEMORY ENGINE", "account_memory_engine.py"),
    ("30/33 OBJECTION LEARNING ENGINE", "objection_learning_engine.py"),
    ("31/33 QUALITY GATE ENGINE", "quality_gate_engine.py"),
    ("32/33 CONTROL TOWER ENGINE", "control_tower_engine.py"),
    ("33/33 PRODUCT DASHBOARD", "product_dashboard.py"),
]


def _selected_steps() -> list[tuple[str, str]]:
    mode = os.environ.get("VELRIX_ORCHESTRATOR_MODE", "full").strip().lower()
    if mode == "scheduled":
        return STEPS[18:]
    if mode == "fast":
        return STEPS[23:]
    return STEPS


def main() -> None:
    steps = _selected_steps()
    mode = os.environ.get("VELRIX_ORCHESTRATOR_MODE", "full").strip().lower() or "full"
    step_timeout = int(os.environ.get("VELRIX_STEP_TIMEOUT_SECONDS", "600"))

    print(f"\n############################################################")
    print(f"  VELRIX HUNTER TURBO ({len(steps)} ADIM / mode={mode}) - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"############################################################\n")

    failures: list[tuple[str, str]] = []
    for title, script in steps:
        print(f"\n--- {title} ({script}) ---")
        try:
            result = subprocess.run([sys.executable, script], check=False, timeout=step_timeout)
            if result.returncode != 0:
                failures.append((script, f"exit {result.returncode}"))
                print(f"[HATA] {script} return code: {result.returncode}")
        except subprocess.TimeoutExpired:
            failures.append((script, f"timeout after {step_timeout}s"))
            print(f"[HATA] {script} {step_timeout}s sonra zaman aşımına uğradı")
        except Exception as exc:
            failures.append((script, f"exception: {exc}"))
            print(f"[HATA] {script} calistirilamadi: {exc}")

    if failures:
        print("\n############################################################")
        print("  HATA OZETI")
        print("############################################################")
        for script, code in failures:
            print(f"- {script}: {code}")
        sys.exit(1)


if __name__ == "__main__":
    main()
