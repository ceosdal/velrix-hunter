from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

BASE_DIR = Path('.')
OUTPUT_DIR = BASE_DIR / 'product_outputs'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WATCHDOG_JSON = OUTPUT_DIR / 'velrix_watchdog.json'
WATCHDOG_MD = OUTPUT_DIR / 'velrix_watchdog.md'
WATCHDOG_ALERTS = OUTPUT_DIR / 'velrix_watchdog_alerts.txt'

TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', os.environ.get('VELRIX_TELEGRAM_BOT_TOKEN', ''))
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID', os.environ.get('VELRIX_TELEGRAM_CHAT_ID', ''))
WATCHDOG_STALE_MINUTES = int(os.environ.get('VELRIX_WATCHDOG_STALE_MINUTES', '25'))
ALERT_ON_MISSING = os.environ.get('VELRIX_WATCHDOG_ALERT_ON_MISSING', '1') != '0'
ALERT_ON_STALE = os.environ.get('VELRIX_WATCHDOG_ALERT_ON_STALE', '1') != '0'
DRY_RUN = os.environ.get('VELRIX_WATCHDOG_DRY_RUN', '0') == '1'

CRITICAL_FILES = [
    BASE_DIR / 'lead_expander.py',
    BASE_DIR / 'orchestrator.py',
    BASE_DIR / '.github' / 'workflows' / 'velrix_hunter.yml',
    BASE_DIR / '.github' / 'workflows' / 'velrix_watchdog.yml',
    BASE_DIR / 'buyers.csv',
    BASE_DIR / 'suppliers.csv',
    OUTPUT_DIR / 'lead_pool.json',
    OUTPUT_DIR / 'velrix_autosend_log.csv',
    OUTPUT_DIR / 'velrix_reply_loop_updates.csv',
    OUTPUT_DIR / 'velrix_control_tower.json',
    BASE_DIR / 'health_report.json',
]


@dataclass
class WatchdogFinding:
    path: str
    status: str
    age_minutes: float | None
    reason: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _safe_write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def _age_minutes(path: Path) -> float | None:
    if not path.exists():
        return None
    try:
        mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        return max(0.0, (_now() - mtime).total_seconds() / 60.0)
    except Exception:
        return None


def _classify(path: Path) -> WatchdogFinding:
    age = _age_minutes(path)
    if not path.exists():
        return WatchdogFinding(path=str(path), status='MISSING', age_minutes=None, reason='file missing')
    if age is not None and age > WATCHDOG_STALE_MINUTES:
        return WatchdogFinding(path=str(path), status='STALE', age_minutes=round(age, 2), reason=f'older than {WATCHDOG_STALE_MINUTES} minutes')
    return WatchdogFinding(path=str(path), status='OK', age_minutes=round(age, 2) if age is not None else None, reason='fresh')


def _render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        '# Velrix Watchdog',
        '',
        f"Generated at: `{payload['generated_at']}`",
        f"Severity: **{payload['severity']}**",
        '',
        '## Critical files',
        '| File | Status | Age (min) | Reason |',
        '|---|---|---:|---|',
    ]
    for item in payload['findings']:
        age = item['age_minutes'] if item['age_minutes'] is not None else ''
        lines.append(f"| {item['path']} | {item['status']} | {age} | {item['reason']} |")
    lines.extend([
        '',
        '## Summary',
        f"- missing: {payload['summary']['missing']}",
        f"- stale: {payload['summary']['stale']}",
        f"- ok: {payload['summary']['ok']}",
        f"- alerts sent: {payload['summary']['alerts_sent']}",
    ])
    return '\n'.join(lines) + '\n'


def _telegram_send(message: str) -> bool:
    if DRY_RUN:
        print(f'[watchdog][dry-run] {message}')
        return True
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False
    try:
        resp = requests.post(
            f'https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage',
            data={'chat_id': TELEGRAM_CHAT_ID, 'text': message},
            timeout=20,
        )
        return resp.status_code < 400
    except Exception:
        return False


def main() -> None:
    findings = [_classify(path) for path in CRITICAL_FILES]
    missing = [f for f in findings if f.status == 'MISSING']
    stale = [f for f in findings if f.status == 'STALE']
    ok = [f for f in findings if f.status == 'OK']

    severity = 'green'
    if missing:
        severity = 'red'
    elif stale:
        severity = 'yellow'

    alerts_sent = 0
    alerts: list[str] = []

    if ALERT_ON_MISSING and missing:
        msg = 'Velrix Watchdog: eksik kritik dosya tespit edildi!\n' + '\n'.join(f'- {f.path}' for f in missing)
        if _telegram_send(msg):
            alerts_sent += 1
            alerts.append(msg)

    if ALERT_ON_STALE and stale:
        msg = 'Velrix Watchdog: eskiyen kritik dosyalar var!\n' + '\n'.join(f'- {f.path} ({f.age_minutes} dk)' for f in stale)
        if _telegram_send(msg):
            alerts_sent += 1
            alerts.append(msg)

    payload = {
        'generated_at': _now_iso(),
        'severity': severity,
        'critical_files': [str(path) for path in CRITICAL_FILES],
        'findings': [asdict(f) for f in findings],
        'summary': {
            'missing': len(missing),
            'stale': len(stale),
            'ok': len(ok),
            'alerts_sent': alerts_sent,
        },
        'settings': {
            'stale_minutes': WATCHDOG_STALE_MINUTES,
            'alert_on_missing': ALERT_ON_MISSING,
            'alert_on_stale': ALERT_ON_STALE,
            'dry_run': DRY_RUN,
        },
    }

    _safe_write_json(WATCHDOG_JSON, payload)
    _safe_write_text(WATCHDOG_MD, _render_markdown(payload))
    _safe_write_text(WATCHDOG_ALERTS, '\n\n'.join(alerts) + ('\n' if alerts else ''))
    print(f"[watchdog] severity={severity} missing={len(missing)} stale={len(stale)} ok={len(ok)} alerts_sent={alerts_sent}")


if __name__ == '__main__':
    main()
