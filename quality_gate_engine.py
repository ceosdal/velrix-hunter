from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path('.')
OUTPUT_DIR = BASE_DIR / 'product_outputs'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

REQUIRED_PATHS = [
    OUTPUT_DIR / 'velrix_action_queue.csv',
    OUTPUT_DIR / 'velrix_autosend_log.csv',
    OUTPUT_DIR / 'velrix_reply_loop_updates.csv',
    OUTPUT_DIR / 'velrix_account_memory.json',
    OUTPUT_DIR / 'velrix_objection_learning.json',
    OUTPUT_DIR / 'velrix_quality_gate.json',
    OUTPUT_DIR / 'velrix_deployment_plan.json',
    OUTPUT_DIR / 'velrix_product_engine_pack.json',
]

OUTPUT_JSON = OUTPUT_DIR / 'velrix_quality_gate.json'
OUTPUT_MD = OUTPUT_DIR / 'velrix_quality_gate.md'
OUTPUT_CSV = OUTPUT_DIR / 'velrix_quality_gate.csv'


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open('r', encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        try:
            return json.loads(path.read_text(encoding='utf-8-sig'))
        except Exception:
            return default


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _safe_write_md(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def _score_gate() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in REQUIRED_PATHS:
        exists = path.exists()
        size = path.stat().st_size if exists else 0
        status = 'PASS' if exists and size > 0 else 'WARN'
        rows.append({
            'artifact': path.name,
            'status': status,
            'size_bytes': size,
            'note': 'available' if status == 'PASS' else 'missing or empty',
        })
    return rows


def main() -> None:
    rows = _score_gate()
    pass_count = sum(1 for r in rows if r['status'] == 'PASS')
    warn_count = sum(1 for r in rows if r['status'] != 'PASS')
    release_ready = pass_count >= len(rows) - 1

    payload = {
        'generated_at': _now_iso(),
        'release_ready': release_ready,
        'pass_count': pass_count,
        'warn_count': warn_count,
        'checks': rows,
        'account_memory_exists': (OUTPUT_DIR / 'velrix_account_memory.json').exists(),
        'objection_learning_exists': (OUTPUT_DIR / 'velrix_objection_learning.json').exists(),
        'quality_gate_exists': True,
    }
    _safe_write_json(OUTPUT_JSON, payload)
    _safe_write_csv(OUTPUT_CSV, ['artifact', 'status', 'size_bytes', 'note'], rows)

    md_lines = [
        '# Velrix Quality Gate',
        '',
        f'Generated at: `{payload["generated_at"]}`',
        '',
        f'Release ready: **{release_ready}**',
        f'Pass: **{pass_count}** | Warn: **{warn_count}**',
        '',
        '| Artifact | Status | Size | Note |',
        '|---|---|---:|---|',
    ]
    for row in rows:
        md_lines.append(f"| {row['artifact']} | {row['status']} | {row['size_bytes']} | {row['note']} |")
    _safe_write_md(OUTPUT_MD, '\n'.join(md_lines) + '\n')
    print(f"[quality] release_ready={release_ready} | pass={pass_count} | warn={warn_count}")


if __name__ == '__main__':
    main()
