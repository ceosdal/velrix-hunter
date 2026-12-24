from __future__ import annotations

import csv
import hashlib
import json
import random
import re
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

BASE = Path('.')
OUT = BASE / 'product_outputs'
OUT.mkdir(parents=True, exist_ok=True)

CFG = BASE / 'social_media_config.json'
MEM = OUT / 'social_media_memory.json'
TREND_JSON = OUT / 'social_media_trend_feed.json'
QUEUE_CSV = OUT / 'social_media_queue.csv'
BRIEF_MD = OUT / 'social_media_brief.md'
STORY_MD = OUT / 'social_media_storyboards.md'

DEFAULTS = {
    'brand_name': 'Velrix AI',
    'timezone_offset_hours': 3,
    'publish_days': 7,
    'items_per_run': 8,
    'max_recent_items': 80,
    'min_similarity': 0.72,
    'trend_sources': [
        {'name': 'google_trends_tr', 'url': 'https://trends.google.com/trends/trendingsearches/daily/rss?geo=TR', 'weight': 3, 'region': 'TR'},
        {'name': 'google_trends_us', 'url': 'https://trends.google.com/trends/trendingsearches/daily/rss?geo=US', 'weight': 2, 'region': 'US'},
        {'name': 'google_news_ai', 'url': 'https://news.google.com/rss/search?q=AI+OR+automation+OR+manufacturing+OR+factory&hl=en-US&gl=US&ceid=US:en', 'weight': 2, 'region': 'global'},
        {'name': 'google_news_tr', 'url': 'https://news.google.com/rss/search?q=yapay+zeka+OR+otomasyon+OR+sanayi+OR+uretim&hl=tr&gl=TR&ceid=TR:tr', 'weight': 2, 'region': 'TR'},
    ],
}

PILLARS = [
    {'id': 'manufacturing_ops', 'label': 'Üretim operasyonları', 'angles': ['duruşların maliyeti', 'tekrar eden kayıp sebepleri', 'vardiya devrinde bilgi kaybı', 'aynı sorunun tekrar etmesi'], 'cta': 'Bir sonraki vardiyada kaybı görünür yap.'},
    {'id': 'buyer_supplier', 'label': 'Alıcı–üretici eşleştirme', 'angles': ['Türkiye üreticisini Avrupa alıcısına bağlamak', 'RFQ sinyalini kaçırmamak', 'doğru firmaya doğru mail', 'yüksek niyetli lead yakalama'], 'cta': 'Doğru eşiği bul, konuşmayı hızlandır.'},
    {'id': 'roi_story', 'label': 'ROI ve kârlılık', 'angles': ['küçük iyileştirmenin büyük tasarrufa dönüşmesi', 'zaman kaybını para kaybına çevirmek', 'verimlilik ile nakit etkisi', 'kanıtlanabilir geri dönüş'], 'cta': 'Rakam konuşsun, varsayım değil.'},
    {'id': 'founder_build', 'label': 'Kurucu / build in public', 'angles': ['ürünü sıfırdan kurmak', '3 haftada önceliklendirme', 'neden bu niş seçildi', 'öğrenme ve iterasyon'], 'cta': 'Kuruluş hikâyesini sahaya bağla.'},
    {'id': 'trend_reaction', 'label': 'Trend reaksiyon', 'angles': ['globalde çalışan formu Türkiye’ye uyarlamak', 'yurt dışındaki örneği lokalize etmek', 'viral formatı marka diline çevirmek', 'trendden faydaya köprü kurmak'], 'cta': 'Trendi kopyalama, yorumla.'},
    {'id': 'trust_proof', 'label': 'Güven ve kanıt', 'angles': ['kanıta dayalı mesaj', 'spam değil, değer', 'profesyonel ve net iletişim', 'güven veren otomasyon'], 'cta': 'Önce güven, sonra teklif.'},
]

FORMATS = {
    'short_video': {'platforms': ['tiktok', 'instagram_reels', 'youtube_shorts'], 'duration': (18, 35), 'ratio': '9:16',
                    'hooks': ['Bir fabrikanın en pahalı hatası çoğu zaman görünmeyen hatadır.', 'Aynı kayıp neden üç kez tekrar eder? Çünkü kayıt var, aksiyon yok.', 'Türkiye’de en büyük para kaybı bazen en basit şeydir.', 'Doğru eşleşme bulunmazsa, iyi üretim bile satılamaz.', 'Bu sistem olmasa her vardiya aynı hatayı yeniden keşfeder.'],
                    'music': ['clean corporate pulse', 'minimal tech beat', 'industrial ambient', 'tight lofi']},
    'carousel': {'platforms': ['instagram_carousel', 'linkedin', 'facebook'], 'duration': (0, 0), 'ratio': '4:5',
                 'hooks': ['Neden bazı fabrikalar aynı sorunu tekrar tekrar yaşıyor?', 'Doğru alıcıyı bulmak neden bu kadar zor?', 'Bir operasyon platformu gerçekten neyi değiştirmeli?', 'Bu 5 hata ROI’yi sessizce bitiriyor.'],
                 'music': ['not applicable']},
    'story': {'platforms': ['instagram_story', 'facebook_story'], 'duration': (0, 0), 'ratio': '9:16',
              'hooks': ['Bugünün tek sorusu:', '3 slaytta problem–çözüm:', 'Bugün hangi kayıp görünmez?'], 'music': ['soft background music']},
    'post': {'platforms': ['linkedin', 'x', 'facebook'], 'duration': (0, 0), 'ratio': '1:1',
             'hooks': ['Bir problem tekrar ediyorsa, çoğu zaman veri değil akış eksiktir.', 'İyi otomasyon hız, kalite ve güveni aynı anda artırır.', 'Üretimde görünmeyen kayıp, kârlılığı sessizce yer.'], 'music': ['not applicable']},
}

LOCAL = [OUT / 'lead_pool.json', OUT / 'platform_self_dev_plan.json', OUT / 'velrix_control_tower.json', OUT / 'velrix_watchdog.json', OUT / 'velrix_reply_loop_updates.csv', OUT / 'velrix_product_brief.md', OUT / 'velrix_product_engine_brief.md']


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso() -> str:
    return now().isoformat()


def clean(v: Any) -> str:
    return re.sub(r'\s+', ' ', str(v or '')).strip()


def read_text(path: Path) -> str:
    if not path.exists():
        return ''
    for enc in ('utf-8', 'utf-8-sig'):
        try:
            return path.read_text(encoding=enc)
        except Exception:
            pass
    return ''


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


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    rows = rows or [{'empty': 'true'}]
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def tok(text: Any) -> set[str]:
    return {t for t in re.split(r'[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]+', clean(text).lower()) if len(t) >= 3}


def sim(a: str, b: str) -> float:
    A, B = tok(a), tok(b)
    return len(A & B) / max(1, len(A | B)) if A and B else 0.0


def sig(*parts: str) -> str:
    raw = ' | '.join(clean(p).lower() for p in parts if clean(p))
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def load_cfg() -> dict[str, Any]:
    cfg = dict(DEFAULTS)
    if CFG.exists():
        payload = read_json(CFG, {})
        if isinstance(payload, dict):
            cfg.update(payload)
    return cfg


def load_mem() -> dict[str, Any]:
    payload = read_json(MEM, {})
    if not isinstance(payload, dict):
        payload = {}
    payload.setdefault('recent_items', [])
    payload.setdefault('format_counts', {})
    payload.setdefault('pillar_counts', {})
    return payload


def load_rss(url: str, source: str, region: str, weight: int) -> list[dict[str, Any]]:
    headers = {'User-Agent': 'Mozilla/5.0 (Velrix Social Engine)'}
    try:
        resp = requests.get(url, headers=headers, timeout=20)
        if resp.status_code >= 400 or not resp.text.strip():
            return []
        root = ET.fromstring(resp.text)
    except Exception:
        return []
    out = []
    for node in root.findall('.//item')[:12]:
        title = clean(node.findtext('title'))
        if not title:
            continue
        out.append({'source': source, 'title': title, 'link': clean(node.findtext('link')), 'summary': clean(node.findtext('description')), 'published': clean(node.findtext('pubDate') or node.findtext('{http://purl.org/dc/elements/1.1/}date')), 'score': weight * 10 + min(20, len(title)), 'region': region})
    return out


def collect_trends(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    items = []
    for s in cfg.get('trend_sources', []):
        if isinstance(s, dict):
            items.extend(load_rss(s.get('url', ''), s.get('name', 'source'), s.get('region', 'global'), int(s.get('weight', 1))))
    items.sort(key=lambda x: (x['score'], x['published']), reverse=True)
    return items


def fallback_trends() -> list[dict[str, Any]]:
    texts = [clean(read_text(p)[:120]) for p in LOCAL if read_text(p)]
    if not texts:
        texts = [
            'Velrix AI focuses on manufacturing operations, buyer-supplier matching, and self-improving workflows.',
            'The platform should explain ROI, reduce repeated losses, and keep content fresh without repetition.',
        ]
    out = []
    for i, t in enumerate(texts[:6]):
        out.append({'source': 'internal_signal', 'title': t or f'Internal signal {i + 1}', 'link': '', 'summary': t[:280], 'published': iso(), 'score': 40 - i, 'region': 'TR'})
    return out


def recent_texts(mem: dict[str, Any]) -> list[str]:
    out = []
    for item in mem.get('recent_items', [])[-40:]:
        if isinstance(item, dict):
            out.append(clean(' '.join([item.get('title', ''), item.get('hook', ''), item.get('caption', ''), item.get('pillar_label', '')])))
    return out


def too_similar(candidate: str, mem: dict[str, Any], threshold: float) -> bool:
    return any(sim(candidate, prev) >= threshold for prev in recent_texts(mem))


def pick_pillar(trend: dict[str, Any], mem: dict[str, Any]) -> dict[str, Any]:
    counts = Counter(mem.get('pillar_counts', {}))
    scored = []
    for p in PILLARS:
        s = 100 - counts.get(p['id'], 0) * 12
        if p['id'] == 'trend_reaction':
            s += 8 if trend.get('region') in ('TR', 'US') else 0
        if p['id'] == 'roi_story' and any(k in trend.get('title', '').lower() for k in ['ai', 'automation', 'factory', 'manufacturing']):
            s += 10
        scored.append((s, p))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def pick_format(idx: int, trend: dict[str, Any]) -> str:
    order = ['short_video', 'carousel', 'story', 'post']
    if trend.get('region') == 'TR' and idx % 2 == 0:
        return 'short_video'
    return order[idx % len(order)]


def hook_for(fmt: str, pillar_label: str, trend: dict[str, Any]) -> str:
    bank = FORMATS[fmt]['hooks']
    return bank[int(sig(fmt, pillar_label, trend.get('title', '')), 16) % len(bank)]


def music_for(fmt: str, trend: dict[str, Any]) -> str:
    bank = FORMATS[fmt]['music']
    return bank[int(sig(fmt, trend.get('title', ''), trend.get('source', '')), 16) % len(bank)] if bank else 'not applicable'


def storyboard_for(fmt: str, pillar: dict[str, Any], trend: dict[str, Any], hook: str) -> tuple[str, str]:
    if fmt == 'short_video':
        scenes = [
            f'1) Hook: {hook}',
            f'2) Problem: {pillar["angles"][0]}',
            f'3) Why it matters: {pillar["angles"][1]}',
            '4) Solution: Velrix AI works the loop',
            f'5) CTA: {pillar["cta"]}',
        ]
        prompt = f'Premium vertical industrial short video for {pillar["label"]}, Turkish voiceover, clean subtitles, factory b-roll, based on "{trend.get("title", "")}".'
        return '\n'.join(f'- {s}' for s in scenes), prompt
    if fmt == 'carousel':
        slides = [
            '1. Başlık: ' + hook,
            '2. Problem: ' + pillar['angles'][0],
            '3. Neden tekrar eder: ' + pillar['angles'][1],
            '4. Ne yapıyoruz: ' + pillar['angles'][2],
            '5. Sonuç: ölçülebilir kazanım',
            '6. CTA: ' + pillar['cta'],
        ]
        prompt = f'Clean editorial carousel for {pillar["label"]}, dark industrial theme, Turkish typography, trend "{trend.get("title", "")}".'
        return '\n'.join(f'- {s}' for s in slides), prompt
    if fmt == 'story':
        frames = [
            'Frame 1: ' + hook,
            'Frame 2: ' + pillar['angles'][0],
            'Frame 3: ' + pillar['angles'][2],
            'Frame 4: ' + pillar['cta'],
        ]
        prompt = f'Story sequence with high contrast, minimal text, industrial brand, trend "{trend.get("title", "")}".'
        return '\n'.join(f'- {s}' for s in frames), prompt
    lines = [
        hook,
        '',
        f"{pillar['angles'][0].capitalize()} bugün neden önemli?",
        f"Velrix AI burada {pillar['angles'][2]} yaklaşımını kullanıyor.",
        '',
        pillar['cta'],
    ]
    prompt = f'LinkedIn-style square post visual for {pillar["label"]}, premium editorial, trend "{trend.get("title", "")}".'
    return '\n'.join(lines), prompt


def caption_for(pillar: dict[str, Any], trend: dict[str, Any], fmt: str) -> str:
    body = [
        f'Velrix AI | {pillar["label"]}',
        f'Trend: {trend.get("title", "")}',
        '',
        pillar['cta'],
        '',
        '#VelrixAI #Manufacturing #AI #Industry40',
    ]
    if fmt == 'short_video':
        body[2] = 'Kısa, net ve sahada uygulanabilir.'
    elif fmt == 'carousel':
        body[2] = 'Kaydır, problem → çözüm → aksiyon akışını gör.'
    elif fmt == 'story':
        body[2] = 'Bugünün 3 slaytlık hızlı notu.'
    return '\n'.join(body)


def build_item(day: str, slot: str, fmt: str, trend: dict[str, Any], pillar: dict[str, Any], mem: dict[str, Any], threshold: float) -> dict[str, Any] | None:
    hook = hook_for(fmt, pillar['label'], trend)
    caption = caption_for(pillar, trend, fmt)
    storyboard, prompt = storyboard_for(fmt, pillar, trend, hook)
    title = f'{pillar["label"]} | {trend.get("title", "")}'
    candidate = ' '.join([title, hook, caption, storyboard, prompt])
    if too_similar(candidate, mem, threshold):
        return None
    return {
        'item_id': sig(day, slot, fmt, trend.get('title', ''), pillar['id']),
        'scheduled_day': day,
        'slot': slot,
        'format_kind': fmt,
        'platform': ','.join(FORMATS[fmt]['platforms']),
        'pillar_id': pillar['id'],
        'pillar_label': pillar['label'],
        'trend_title': trend.get('title', ''),
        'trend_source': trend.get('source', ''),
        'trend_region': trend.get('region', ''),
        'title': title,
        'hook': hook,
        'caption': caption,
        'storyboard': storyboard,
        'music_cue': music_for(fmt, trend),
        'asset_prompt': prompt,
        'cta': pillar['cta'],
        'uniqueness_score': max(20, 100 - min(60, sum(1 for t in recent_texts(mem) if sim(candidate, t) > 0.45) * 10)),
        'aspect_ratio': FORMATS[fmt]['ratio'],
        'duration_seconds': random.randint(*FORMATS[fmt]['duration']) if fmt == 'short_video' else 0,
        'status': 'draft',
    }


def build_schedule(cfg: dict[str, Any], trends: list[dict[str, Any]], mem: dict[str, Any]) -> list[dict[str, Any]]:
    tz = timezone(timedelta(hours=int(cfg.get('timezone_offset_hours', 3))))
    now = datetime.now(tz)
    target = int(cfg.get('items_per_run', 8))
    days = int(cfg.get('publish_days', 7))
    threshold = float(cfg.get('min_similarity', 0.72))
    slots = ['morning', 'midday', 'evening', 'bonus']
    items: list[dict[str, Any]] = []

    if not trends:
        trends = fallback_trends()

    for idx, trend in enumerate(trends[:24]):
        if len(items) >= target:
            break
        pillar = pick_pillar(trend, mem)
        fmt = pick_format(idx, trend)
        day = (now + timedelta(days=min(days - 1, idx // 2))).strftime('%Y-%m-%d')
        item = build_item(day, slots[idx % len(slots)], fmt, trend, pillar, mem, threshold)
        if item:
            items.append(item)

    if len(items) < target:
        for idx, pillar in enumerate(PILLARS):
            if len(items) >= target:
                break
            trend = trends[idx % len(trends)]
            fmt = 'short_video' if len(items) % 2 == 0 else 'carousel'
            day = (now + timedelta(days=min(days - 1, len(items) // 2))).strftime('%Y-%m-%d')
            item = build_item(day, slots[len(items) % len(slots)], fmt, trend, pillar, mem, threshold)
            if item:
                items.append(item)

    return items[:target]


def render_brief(items: list[dict[str, Any]], trends: list[dict[str, Any]], cfg: dict[str, Any], mem: dict[str, Any]) -> str:
    lines = [
        '# Social Media Autopilot Brief',
        '',
        f'Generated at: `{iso()}`',
        f'Brand: **{cfg.get("brand_name", "Velrix AI")}**',
        f'Recent items remembered: **{len(mem.get("recent_items", []))}**',
        '',
        '## Top trends',
    ]
    for trend in trends[:10]:
        lines.append(f'- [{trend.get("source", "")}] {trend.get("title", "")} ({trend.get("region", "")})')
    lines.append('')
    lines.append('## Planned content')
    for item in items:
        lines.append(f'- {item["scheduled_day"]} / {item["slot"]} / {item["format_kind"]} / {item["title"]} / score {item["uniqueness_score"]}')
    lines.append('')
    lines.append('## Rules')
    lines.extend([
        '- Never repeat an intro if similarity is high.',
        '- Keep the visual language premium and industrial.',
        '- Localize foreign formats into Turkish and Velrix brand examples.',
        '- Use royalty-free or self-produced audio only.',
        '- Tie every item to an operational or commercial point.',
    ])
    return '\n'.join(lines) + '\n'


def render_storyboards(items: list[dict[str, Any]]) -> str:
    lines = ['# Social Storyboards', '']
    for item in items:
        lines.extend([f'## {item["title"]}', f'- format: {item["format_kind"]}', f'- trend: {item["trend_title"]}', f'- cue: {item["music_cue"]}', '', item["storyboard"], ''])
    return '\n'.join(lines)


def update_memory(mem: dict[str, Any], items: list[dict[str, Any]]) -> dict[str, Any]:
    recent = list(mem.get('recent_items', []))
    for item in items:
        recent.append({k: item[k] for k in ('item_id', 'title', 'hook', 'caption', 'pillar_id', 'pillar_label', 'format_kind', 'trend_title', 'trend_source')})
        recent[-1]['created_at'] = iso()
    mem['recent_items'] = recent[-80:]
    fmt_counts = Counter(mem.get('format_counts', {}))
    pillar_counts = Counter(mem.get('pillar_counts', {}))
    for item in items:
        fmt_counts[item['format_kind']] += 1
        pillar_counts[item['pillar_id']] += 1
    mem['format_counts'] = dict(fmt_counts)
    mem['pillar_counts'] = dict(pillar_counts)
    mem['last_run_at'] = iso()
    return mem


def main() -> None:
    cfg = load_cfg()
    mem = load_mem()
    trends = collect_trends(cfg)
    if len(trends) < 6:
        trends.extend(fallback_trends())

    items = build_schedule(cfg, trends, mem)
    mem = update_memory(mem, items)

    write_json(MEM, mem)
    write_json(TREND_JSON, {'generated_at': iso(), 'trends': trends})
    write_csv(QUEUE_CSV, items)
    write_text(BRIEF_MD, render_brief(items, trends, cfg, mem))
    write_text(STORY_MD, render_storyboards(items))

    print(f'[social-media] items={len(items)} trends={len(trends)} queue={QUEUE_CSV}')


if __name__ == '__main__':
    main()
