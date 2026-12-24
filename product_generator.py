from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path('.')
OUTPUT_DIR = BASE_DIR / 'product_outputs'
OUTPUT_JSON = OUTPUT_DIR / 'velrix_product_plan.json'
OUTPUT_CSV = OUTPUT_DIR / 'velrix_product_backlog.csv'
OUTPUT_MD = OUTPUT_DIR / 'velrix_product_brief.md'
OUTPUT_PRD = OUTPUT_DIR / 'velrix_prd.md'
OUTPUT_ACTIONS = OUTPUT_DIR / 'velrix_product_actions.txt'

INPUT_FILES = [
    'autonomous_research.json',
    'autonomous_research_brief.md',
    'source_trust_scores.json',
    'pilot_priority.json',
    'objection_playbook.json',
    'telemetry_snapshot.json',
    'outcome_attribution.json',
    'product_dashboard.json',
    'product_improver.json',
    'daily_brief.txt',
    'velrix_brief.txt',
    'velrix_pipeline.csv',
    'leads_ready.csv',
    'matches_ready.csv',
    'supplier_backlog.csv',
]

FEATURE_TEMPLATES = {
    'source_discovery': {
        'title': 'Otonom Kaynak Keşfi',
        'problem': 'Statik kaynak listeleri çabuk eskir ve yeni fırsatlar kaçırılır.',
        'solution': 'Sistem yeni kaynakları kendi bulur, skorlar ve watchlist oluşturur.',
        'acceptance': [
            'Yeni kaynak en az iki farklı public feed veya yerel veri dosyasından önerilebilir.',
            'Her kaynak için güven skoru, konu etiketi ve son görülme zamanı vardır.',
            'Kullanıcı watchlist çıktısını tek dosyada görebilir.',
        ],
        'metric': 'Yeni kaynak/hafta',
    },
    'matchmaking': {
        'title': 'Üretici-Alıcı Eşleştirme',
        'problem': 'Alıcı ihtiyacı ile üretici kapasitesi elle eşleşir ve zaman kaybı oluşur.',
        'solution': 'İhtiyaç ve kapasite skoru ile eşleşme önerileri üretir.',
        'acceptance': [
            'Eşleşme skoru 0-100 arası hesaplanır.',
            'En az üç neden açıklaması üretilir.',
            'Aynı hedef tekrar işlenmez.',
        ],
        'metric': 'Eşleşme başına yanıt oranı',
    },
    'pilot_priority': {
        'title': 'Pilot Önceliklendirme',
        'problem': 'Tüm adaylar aynı öncelikte değerlendirilirse satış ve pilot döngüsü yavaşlar.',
        'solution': 'Trust, urgency ve match skorunu birleştirerek ilk 10 hedefi seçer.',
        'acceptance': [
            'Pilot puanı 0-100 aralığında hesaplanır.',
            'Hedefler recommended_action ile sınıflanır.',
            'Kuyruk CSV ve md brief üretilir.',
        ],
        'metric': 'Pilot dönüşüm oranı',
    },
    'objection_handling': {
        'title': 'İtiraz Zekâsı',
        'problem': 'ERP var, bütçe yok, şimdi zamanı değil gibi itirazlar cevaplanmadığında satış kapanmaz.',
        'solution': 'Sık görülen itirazlara kısa, güven veren ve düşük baskılı cevaplar üretir.',
        'acceptance': [
            'En az 5 itiraz kategorisi desteklenir.',
            'Her kategori için önerilen yanıt ve takip notu vardır.',
            'Çıktı md ve json formatında saklanır.',
        ],
        'metric': 'İtiraz sonrası görüşme oranı',
    },
    'roi_story': {
        'title': 'ROI Hikâyesi',
        'problem': 'Ürün değerini sayı ile anlatmayan ekipler yatırım ve satışta zorlanır.',
        'solution': 'Saat, hata, gecikme ve maliyet kazanımını tek çatı altında raporlar.',
        'acceptance': [
            'Tahmini kazanç TL veya EUR bazında ifade edilir.',
            'Ürün briefinde önce/sonra etkisi bulunur.',
            'Süreçler için insan diliyle anlatım sağlanır.',
        ],
        'metric': 'Tahmini net fayda',
    },
    'product_feedback': {
        'title': 'Ürün Geri Besleme Döngüsü',
        'problem': 'Sahadan gelen sinyaller ürüne otomatik geri yazılmazsa öğrenme yavaşlar.',
        'solution': 'Telemetry ve outcome sinyallerini backlog maddelerine dönüştürür.',
        'acceptance': [
            'Her backlog maddesi bir kaynak kanıtı ile ilişkilidir.',
            'Öncelik ve sahiplik alanları bulunur.',
            'PRD ve aksiyon listesi otomatik üretilir.',
        ],
        'metric': 'Backlog-to-release cycle time',
    },
}

CATEGORY_SYNONYMS = {
    'source_discovery': ('source trust', 'watchlist', 'autonomous research', 'discovery', 'feed'),
    'matchmaking': ('match', 'supplier', 'buyer', 'rfq', 'capacity', 'lead time'),
    'pilot_priority': ('pilot', 'priority', 'queue', 'trust_score', 'recommended_action'),
    'objection_handling': ('objection', 'budget', 'trust', 'integration', 'existing erp'),
    'roi_story': ('roi', 'value', 'cost', 'savings', 'hours', 'time', 'fayda'),
    'product_feedback': ('telemetry', 'attribution', 'dashboard', 'improver', 'feedback'),
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _safe_read_text(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding='utf-8')
    except Exception:
        try:
            return path.read_text(encoding='utf-8-sig')
        except Exception:
            return ""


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


def _safe_read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    try:
        with path.open('r', encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _safe_write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding='utf-8')


def _tokenize(text: Any) -> set[str]:
    return {tok for tok in re.split(r"[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]+", _clean(text).lower()) if len(tok) >= 3}


def _collect_corpus() -> dict[str, Any]:
    texts: list[str] = []
    metrics = Counter()
    evidence: list[str] = []

    for file_name in INPUT_FILES:
        path = BASE_DIR / file_name
        if path.suffix.lower() == '.csv':
            for row in _safe_read_csv(path):
                row_text = ' '.join(_clean(v) for v in row.values() if _clean(v))
                if row_text:
                    texts.append(row_text)
                    evidence.append(f'CSV:{file_name}')
                    metrics['csv_rows'] += 1
        else:
            content = _safe_read_text(path)
            if content:
                texts.append(content)
                evidence.append(f'FILE:{file_name}')
                metrics['files_read'] += 1
                if path.suffix.lower() == '.json':
                    payload = _safe_read_json(path, None)
                    if isinstance(payload, dict):
                        metrics['json_objects'] += len(payload)

    if not texts:
        texts = [
            'Velrix AI should manage manufacturing workflows, sourcing, demo data requests, trust, and ROI.',
            'Need features for matching, research, outreach, objections, telemetry, and dashboards.',
        ]

    token_counts = Counter()
    for text in texts:
        for tok in _tokenize(text):
            token_counts[tok] += 1

    return {
        'texts': texts,
        'token_counts': token_counts,
        'metrics': metrics,
        'evidence': evidence,
    }


def _category_score(category: str, corpus_tokens: Counter[str]) -> tuple[int, list[str]]:
    synonyms = CATEGORY_SYNONYMS[category]
    hits = 0
    reasons: list[str] = []
    for syn in synonyms:
        syn_tokens = _tokenize(syn)
        score = sum(corpus_tokens.get(tok, 0) for tok in syn_tokens)
        if score:
            hits += score
            reasons.append(f'{syn}:{score}')

    base = min(hits * 5, 55)
    if category == 'product_feedback':
        base += 8
    if category == 'roi_story':
        base += 5 if corpus_tokens.get('roi', 0) else 0
    if category == 'source_discovery':
        base += 5 if corpus_tokens.get('research', 0) or corpus_tokens.get('watchlist', 0) else 0

    return min(base, 100), reasons


def _extract_theme_scores(corpus_tokens: Counter[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for category, template in FEATURE_TEMPLATES.items():
        score, reasons = _category_score(category, corpus_tokens)
        if score <= 0:
            continue
        rows.append({
            'category': category,
            'title': template['title'],
            'problem': template['problem'],
            'solution': template['solution'],
            'acceptance': template['acceptance'],
            'metric': template['metric'],
            'priority_score': score,
            'reasons': reasons,
        })
    rows.sort(key=lambda r: r['priority_score'], reverse=True)
    return rows


def _build_prd(themes: list[dict[str, Any]], corpus: dict[str, Any]) -> str:
    top = themes[:5]
    text_lines = [
        '# Velrix Product Brief',
        '',
        f'Generated at: `{_now_iso()}`',
        '',
        '## Core direction',
        'Velrix should evolve into a self-improving manufacturing operating system that researches, matches, prioritizes, handles objections, and generates product changes from real signals.',
        '',
        '## Top product bets',
    ]
    for item in top:
        text_lines.extend([
            f"### {item['title']}",
            f"Problem: {item['problem']}",
            f"Solution: {item['solution']}",
            f"Metric: {item['metric']}",
            'Acceptance criteria:',
        ])
        for ac in item['acceptance']:
            text_lines.append(f'- {ac}')
        text_lines.append('')

    text_lines.extend([
        '## Evidence used',
        f"- files read: {corpus['metrics'].get('files_read', 0)}",
        f"- csv rows read: {corpus['metrics'].get('csv_rows', 0)}",
        f"- json objects observed: {corpus['metrics'].get('json_objects', 0)}",
        '',
        '## Next release commitments',
        '- Prioritize source trust + pilot queue before broad automation.',
        '- Keep outreach trust-first and anchored to verified evidence.',
        '- Convert telemetry and objection patterns into backlog items automatically.',
    ])
    return '\n'.join(text_lines)


def _build_actions(themes: list[dict[str, Any]]) -> str:
    lines = ['Velrix Product Actions', '']
    for i, item in enumerate(themes[:10], start=1):
        lines.append(f'{i}. Build {item["title"]} — priority {item["priority_score"]}/100')
        lines.append(f'   - problem: {item["problem"]}')
        lines.append(f'   - metric: {item["metric"]}')
        lines.append(f'   - evidence: {", ".join(item["reasons"]) or "corpus signal"}')
    return '\n'.join(lines) + '\n'


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    corpus = _collect_corpus()
    themes = _extract_theme_scores(corpus['token_counts'])

    backlog_rows: list[dict[str, Any]] = []
    for idx, item in enumerate(themes, start=1):
        backlog_rows.append({
            'rank': idx,
            'category': item['category'],
            'feature': item['title'],
            'priority_score': item['priority_score'],
            'problem': item['problem'],
            'solution': item['solution'],
            'metric': item['metric'],
            'evidence': ' | '.join(item['reasons']),
            'acceptance_criteria': ' || '.join(item['acceptance']),
        })

    payload = {
        'generated_at': _now_iso(),
        'corpus_metrics': dict(corpus['metrics']),
        'feature_count': len(themes),
        'top_features': themes[:10],
    }

    _safe_write_json(OUTPUT_JSON, payload)
    _safe_write_csv(
        OUTPUT_CSV,
        ['rank', 'category', 'feature', 'priority_score', 'problem', 'solution', 'metric', 'evidence', 'acceptance_criteria'],
        backlog_rows,
    )
    _safe_write_text(OUTPUT_PRD, _build_prd(themes, corpus))
    _safe_write_text(OUTPUT_ACTIONS, _build_actions(themes))

    brief_lines = [
        '# Velrix Product Generation Brief',
        '',
        f'Generated at: `{payload["generated_at"]}`',
        '',
        f'Feature count: **{len(themes)}**',
        '',
        '## Top priorities',
    ]
    for item in themes[:8]:
        brief_lines.append(f'- {item["title"]} ({item["priority_score"]}/100)')
    brief_lines.extend([
        '',
        '## Outputs',
        f'- `{OUTPUT_JSON.name}`',
        f'- `{OUTPUT_CSV.name}`',
        f'- `{OUTPUT_PRD.name}`',
        f'- `{OUTPUT_ACTIONS.name}`',
    ])
    _safe_write_text(OUTPUT_MD, '\n'.join(brief_lines) + '\n')

    print(f'[product] {len(themes)} product bets -> {OUTPUT_JSON}')


if __name__ == '__main__':
    main()
