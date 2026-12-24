from __future__ import annotations

import csv
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib import error, request

BASE = Path('.')
OUT = BASE / 'product_outputs'
OUT.mkdir(parents=True, exist_ok=True)

CFG = BASE / 'social_media_config.json'
QUEUE_CSV = OUT / 'social_media_queue.csv'
MEM = OUT / 'social_media_memory.json'
PUBLISH_LOG = OUT / 'social_media_publish_log.csv'
PUBLISHED_JSON = OUT / 'social_media_published.json'
BRIEF_MD = OUT / 'social_media_publish_brief.md'

DEFAULT_HEADERS = {
    'Content-Type': 'application/json',
    'User-Agent': 'Velrix-Social-Publisher/1.0',
}

DEFAULT_TARGETS = [
    {
        'name': 'webhook_primary',
        'enabled': True,
        'endpoint_env': 'SOCIAL_PUBLISH_WEBHOOK_URL',
        'token_env': 'SOCIAL_PUBLISH_TOKEN',
        'method': 'POST',
    },
]


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso() -> str:
    return now().isoformat()


def clean(v: Any) -> str:
    return re.sub(r'\s+', ' ', str(v or '')).strip()


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    for enc in ('utf-8', 'utf-8-sig'):
        try:
            return json.loads(path.read_text(encoding=enc))
        except Exception:
            pass
    return default


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open('r', encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def load_cfg() -> dict[str, Any]:
    cfg = {}
    if CFG.exists():
        payload = read_json(CFG, {})
        if isinstance(payload, dict):
            cfg.update(payload)
    cfg.setdefault('brand_name', 'Velrix AI')
    cfg.setdefault('publish_targets', DEFAULT_TARGETS)
    return cfg


def load_queue() -> list[dict[str, Any]]:
    rows = safe_read_csv(QUEUE_CSV)
    out: list[dict[str, Any]] = []
    for row in rows:
        if not row:
            continue
        out.append(row)
    return out


def load_published() -> set[str]:
    payload = read_json(PUBLISHED_JSON, {})
    published: set[str] = set()
    if isinstance(payload, dict):
        for item in payload.get('published_ids', []):
            published.add(str(item))
    return published


def save_published(published: set[str]) -> None:
    write_json(PUBLISHED_JSON, {'generated_at': iso(), 'published_ids': sorted(published)})


def build_message(item: dict[str, Any], cfg: dict[str, Any]) -> str:
    parts = [
        clean(item.get('title')) or f"{cfg.get('brand_name', 'Velrix AI')} update",
        clean(item.get('hook')),
        clean(item.get('caption')),
        clean(item.get('cta')),
        clean(item.get('trend_title')),
    ]
    return '\n\n'.join(p for p in parts if p)


def build_payload(item: dict[str, Any], cfg: dict[str, Any], target: dict[str, Any]) -> dict[str, Any]:
    return {
        'brand_name': cfg.get('brand_name', 'Velrix AI'),
        'item_id': item.get('item_id'),
        'title': item.get('title'),
        'format_kind': item.get('format_kind'),
        'platform': item.get('platform'),
        'pillar_label': item.get('pillar_label'),
        'trend_title': item.get('trend_title'),
        'trend_source': item.get('trend_source'),
        'trend_region': item.get('trend_region'),
        'caption': item.get('caption'),
        'hook': item.get('hook'),
        'storyboard': item.get('storyboard'),
        'asset_prompt': item.get('asset_prompt'),
        'music_cue': item.get('music_cue'),
        'cta': item.get('cta'),
        'aspect_ratio': item.get('aspect_ratio'),
        'duration_seconds': item.get('duration_seconds'),
        'status': 'publish_request',
        'published_at': iso(),
        'target': target.get('name', 'webhook_primary'),
        'message': build_message(item, cfg),
    }


def post_json(url: str, payload: dict[str, Any], token: str = '') -> tuple[int, str]:
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    headers = dict(DEFAULT_HEADERS)
    if token:
        headers['Authorization'] = f'Bearer {token}'
    req = request.Request(url, data=body, headers=headers, method='POST')
    try:
        with request.urlopen(req, timeout=60) as resp:
            status = getattr(resp, 'status', 200)
            text = resp.read().decode('utf-8', errors='ignore')
            return status, text
    except error.HTTPError as exc:
        try:
            text = exc.read().decode('utf-8', errors='ignore')
        except Exception:
            text = str(exc)
        return exc.code, text
    except Exception as exc:
        return 0, str(exc)


def render_brief(rows: list[dict[str, Any]], targets: list[dict[str, Any]]) -> str:
    lines = [
        '# Social Publish Brief',
        '',
        f'Generated at: `{iso()}`',
        f'Targets configured: **{len(targets)}**',
        f'Items processed: **{len(rows)}**',
        '',
        '## Targets',
    ]
    for t in targets:
        lines.append(f"- {t.get('name', '')} | enabled={t.get('enabled', True)} | endpoint_env={t.get('endpoint_env', '')}")
    lines.append('')
    lines.append('## Recent publish results')
    for row in rows[:20]:
        lines.append(f"- {row.get('item_id', '')} | {row.get('target', '')} | {row.get('status', '')} | {row.get('message', '')[:120]}")
    lines.append('')
    lines.append('## Notes')
    lines.append('- This engine publishes queue items directly to configured endpoints.')
    lines.append('- If no endpoint is configured, items are skipped and remain available in the queue.')
    lines.append('- Successful publishes are tracked in `social_media_published.json`.')
    return '\n'.join(lines) + '\n'


def main() -> None:
    cfg = load_cfg()
    queue = load_queue()
    published = load_published()
    targets = cfg.get('publish_targets', DEFAULT_TARGETS)
    if not isinstance(targets, list):
        targets = DEFAULT_TARGETS

    fieldnames = [
        'published_at', 'item_id', 'target', 'status', 'http_status', 'endpoint', 'title', 'format_kind',
        'platform', 'pillar_label', 'trend_title', 'message', 'response_excerpt', 'attempts'
    ]
    log_rows: list[dict[str, Any]] = []
    attempts_by_item: dict[str, int] = {}

    for item in queue:
        item_id = clean(item.get('item_id'))
        if not item_id or item_id in published:
            continue
        for target in targets:
            if not isinstance(target, dict) or not target.get('enabled', True):
                continue
            endpoint_env = clean(target.get('endpoint_env'))
            endpoint = clean(os.environ.get(endpoint_env, '')) if endpoint_env else clean(target.get('endpoint', ''))
            token_env = clean(target.get('token_env'))
            token = clean(os.environ.get(token_env, '')) if token_env else clean(target.get('token', ''))
            if not endpoint:
                log_rows.append({
                    'published_at': iso(), 'item_id': item_id, 'target': target.get('name', 'unknown'), 'status': 'skipped',
                    'http_status': 0, 'endpoint': '', 'title': item.get('title', ''), 'format_kind': item.get('format_kind', ''),
                    'platform': item.get('platform', ''), 'pillar_label': item.get('pillar_label', ''), 'trend_title': item.get('trend_title', ''),
                    'message': build_message(item, cfg)[:220], 'response_excerpt': 'no endpoint configured', 'attempts': attempts_by_item.get(item_id, 0)
                })
                continue

            payload = build_payload(item, cfg, target)
            status, response_text = post_json(endpoint, payload, token)
            attempts_by_item[item_id] = attempts_by_item.get(item_id, 0) + 1
            ok = 200 <= status < 300
            log_rows.append({
                'published_at': iso(),
                'item_id': item_id,
                'target': target.get('name', 'unknown'),
                'status': 'published' if ok else 'failed',
                'http_status': status,
                'endpoint': endpoint,
                'title': item.get('title', ''),
                'format_kind': item.get('format_kind', ''),
                'platform': item.get('platform', ''),
                'pillar_label': item.get('pillar_label', ''),
                'trend_title': item.get('trend_title', ''),
                'message': payload.get('message', '')[:220],
                'response_excerpt': response_text[:220],
                'attempts': attempts_by_item.get(item_id, 0),
            })
            if ok:
                published.add(item_id)
                break

    if log_rows:
        safe_write_csv(PUBLISH_LOG, fieldnames, log_rows)
        save_published(published)
        write_text(BRIEF_MD, render_brief(log_rows, targets))
        print(f"[social-publish] published={sum(1 for r in log_rows if r['status'] == 'published')} logs={PUBLISH_LOG}")
    else:
        write_text(BRIEF_MD, render_brief([], targets))
        print('[social-publish] no eligible queue items found')


if __name__ == '__main__':
    main()
