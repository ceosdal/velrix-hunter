from __future__ import annotations

import csv
import json
import string
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse

import requests

BASE_DIR = Path('.')
OUTPUT_JSON = BASE_DIR / 'autonomous_research.json'
OUTPUT_MD = BASE_DIR / 'autonomous_research_brief.md'
QUERIES_FILE = BASE_DIR / 'autonomous_research_queries.json'
WATCHLIST_FILE = BASE_DIR / 'autonomous_research_watchlist.csv'
MEMORY_FILE = BASE_DIR / 'autonomous_research_memory.json'
SEED_FILE = BASE_DIR / 'autonomous_research_seed_terms.json'

LOCAL_CSV_FILES = [
    'intel_signals.csv',
    'signals_found.csv',
    'signals_qualified.csv',
    'leads_ready.csv',
    'matches_ready.csv',
    'suppliers.csv',
    'tr_suppliers_discovered.csv',
    'tr_suppliers_clean.csv',
]

LOCAL_JSON_FILES = [
    'intel_memory.json',
    'tr_supplier_memory.json',
    'product_memory.json',
    'telemetry_snapshot.json',
    'support_intelligence.json',
    'outcome_attribution.json',
    'feature_flags.json',
    'experiment_registry.json',
]

HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    )
}

PUNCT_TABLE = str.maketrans({ch: ' ' for ch in string.punctuation})

STOPWORDS = {
    'the', 'and', 'for', 'with', 'from', 'that', 'this', 'your', 'you', 'are', 'was',
    'have', 'has', 'had', 'all', 'any', 'can', 'could', 'will', 'would', 'into', 'over',
    'under', 'about', 'what', 'when', 'where', 'why', 'how', 'which', 'who', 'whom',
    'more', 'most', 'less', 'than', 'then', 'them', 'they', 'their', 'there', 'been',
    'also', 'not', 'but', 'our', 'out', 'per', 'new', 'old', 'use', 'used', 'using',
    've', 'veya', 'ama', 'gibi', 'icin', 'için', 'ile', 'bir', 'bu', 'su', 'şu', 'da', 'de', 've',
    'olan', 'cok', 'çok', 'daha', 'gun', 'gün', 'günlük', 'kayit', 'kayıt',
}

DEFAULT_SEEDS = [
    'manufacturing', 'rfq', 'supplier', 'buyer', 'factory', 'production', 'operations',
    'quality', 'maintenance', 'workflow', 'onboarding', 'approval', 'lead time',
    'precision machining', 'cnc', 'sheet metal', 'industrial automation', 'erp', 'jira',
    'turkiye', 'europe', 'germany', 'netherlands', 'france', 'sweden',
]

MAX_TERMS = 18
MAX_QUERIES = 18
MAX_ITEMS_PER_QUERY = 8
REQUEST_TIMEOUT = 12

FEED_ENDPOINTS = [
    ('google_news', 'https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en'),
    ('reddit', 'https://www.reddit.com/search.rss?q={query}&sort=new&t=month'),
    ('hn', 'https://hn.algolia.com/api/v1/search_by_date?query={query}&tags=story'),
]

TR_TRENDS_URL = 'https://trends.google.com/trends/trendingsearches/daily/rss?geo=TR'


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _clean(value: Any) -> str:
    return ' '.join(str(value or '').split()).strip()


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
        return default


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')


def _safe_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _tokenize(value: Any) -> list[str]:
    text = _clean(value).lower().translate(PUNCT_TABLE)
    return [
        token
        for token in text.split()
        if len(token) >= 3 and token not in STOPWORDS and not token.isdigit()
    ]


def _flatten_json(value: Any) -> str:
    pieces: list[str] = []
    if isinstance(value, dict):
        for key, subvalue in value.items():
            if key in {'url', 'link', 'source_url', 'subject', 'title', 'name', 'company', 'domain', 'text'}:
                pieces.append(_clean(subvalue))
            pieces.append(_flatten_json(subvalue))
    elif isinstance(value, list):
        for item in value:
            pieces.append(_flatten_json(item))
    elif isinstance(value, (str, int, float, bool)):
        pieces.append(_clean(value))
    return ' '.join(part for part in pieces if part)


def _collect_local_corpus() -> tuple[list[str], Counter[str]]:
    corpus: list[str] = []
    term_counts: Counter[str] = Counter()

    for file_name in LOCAL_CSV_FILES:
        rows = _safe_read_csv(BASE_DIR / file_name)
        for row in rows:
            row_text = ' '.join(_clean(row.get(key, '')) for key in row.keys() if _clean(row.get(key, '')))
            if not row_text:
                continue
            corpus.append(row_text)
            for token in _tokenize(row_text):
                term_counts[token] += 1

    for file_name in LOCAL_JSON_FILES:
        payload = _safe_read_json(BASE_DIR / file_name, None)
        if payload is None:
            continue
        text = _flatten_json(payload)
        if not text:
            continue
        corpus.append(text)
        for token in _tokenize(text):
            term_counts[token] += 1

    if not corpus:
        corpus.extend(DEFAULT_SEEDS)
        for seed in DEFAULT_SEEDS:
            for token in _tokenize(seed):
                term_counts[token] += 1

    return corpus, term_counts


def _expand_seed_terms(term_counts: Counter[str]) -> list[str]:
    seeds: list[str] = []
    for term, _count in term_counts.most_common():
        if len(seeds) >= MAX_TERMS:
            break
        if term in STOPWORDS:
            continue
        if term not in seeds:
            seeds.append(term)

    for fallback in DEFAULT_SEEDS:
        if len(seeds) >= MAX_TERMS:
            break
        if fallback not in seeds:
            seeds.append(fallback)

    return seeds[:MAX_TERMS]


def _build_queries(seeds: list[str]) -> list[dict[str, str]]:
    queries: list[dict[str, str]] = []
    seen: set[str] = set()

    for seed in seeds:
        if not seed:
            continue

        variants = [
            f'{seed} RFQ',
            f'{seed} supplier',
            f'{seed} manufacturer',
            f'{seed} Europe',
            f'{seed} Türkiye',
            f'{seed} benchmark',
        ]

        for variant in variants:
            q = _clean(variant)
            key = q.lower()
            if not q or key in seen:
                continue
            seen.add(key)
            intent = 'market_research'
            if 'rfq' in key or 'supplier' in key:
                intent = 'sourcing'
            elif 'benchmark' in key or 'lead time' in key or 'quality' in key:
                intent = 'competitive_intel'
            queries.append({'topic': seed, 'query': q, 'intent': intent})
            if len(queries) >= MAX_QUERIES:
                return queries

    return queries


def _domain_from_url(url: str) -> str:
    try:
        parsed = urlparse(url)
        return (parsed.netloc or '').replace('www.', '').lower()
    except Exception:
        return ''


def _parse_rss_items(xml_text: str, feed_name: str, query: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return items

    for item in root.findall('.//item')[:MAX_ITEMS_PER_QUERY]:
        title = _clean(item.findtext('title'))
        link = _clean(item.findtext('link'))
        desc = _clean(item.findtext('description'))
        pub_date = _clean(item.findtext('pubDate'))
        items.append({
            'feed': feed_name,
            'query': query,
            'title': title,
            'url': link,
            'summary': desc,
            'published_at': pub_date,
            'domain': _domain_from_url(link),
        })
    return items


def _fetch_rss(url: str, feed_name: str, query: str) -> list[dict[str, Any]]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return []
        return _parse_rss_items(resp.text, feed_name, query)
    except Exception:
        return []


def _fetch_google_news(query: str) -> list[dict[str, Any]]:
    return _fetch_rss(FEED_ENDPOINTS[0][1].format(query=quote_plus(query)), 'google_news', query)


def _fetch_reddit(query: str) -> list[dict[str, Any]]:
    return _fetch_rss(FEED_ENDPOINTS[1][1].format(query=quote_plus(query)), 'reddit', query)


def _fetch_hn(query: str) -> list[dict[str, Any]]:
    url = FEED_ENDPOINTS[2][1].format(query=quote_plus(query))
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return []
        payload = resp.json()
    except Exception:
        return []

    items: list[dict[str, Any]] = []
    for hit in payload.get('hits', [])[:MAX_ITEMS_PER_QUERY]:
        title = _clean(hit.get('title') or hit.get('story_title'))
        link = _clean(hit.get('url') or hit.get('story_url'))
        if not title and not link:
            continue
        items.append({
            'feed': 'hn',
            'query': query,
            'title': title,
            'url': link,
            'summary': _clean(hit.get('comment_text')),
            'published_at': _clean(hit.get('created_at')),
            'domain': _domain_from_url(link),
        })
    return items


def _fetch_trends_tr() -> list[dict[str, Any]]:
    return _fetch_rss(TR_TRENDS_URL, 'google_trends_tr', 'trending_now')


def _parse_published_at(value: str) -> datetime | None:
    value = _clean(value)
    if not value:
        return None
    try:
        return parsedate_to_datetime(value)
    except Exception:
        pass

    for fmt in ('%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%SZ', '%Y-%m-%d %H:%M:%S'):
        try:
            dt = datetime.strptime(value, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except Exception:
            continue
    return None


def _score_item(item: dict[str, Any], query_tokens: set[str]) -> tuple[int, list[str]]:
    tokens = set(_tokenize(item.get('title', ''))) | set(_tokenize(item.get('summary', ''))) | set(_tokenize(item.get('domain', '')))
    overlap = sorted(tokens.intersection(query_tokens))

    score = 0
    reasons: list[str] = []

    if overlap:
        score += min(10 + len(overlap) * 8, 52)
        reasons.append('term_overlap=' + ','.join(overlap[:5]))

    feed = item.get('feed', '')
    if feed == 'google_news':
        score += 12
        reasons.append('news_priority')
    elif feed == 'google_trends_tr':
        score += 10
        reasons.append('trend_signal')
    elif feed == 'reddit':
        score += 6
        reasons.append('community_signal')
    elif feed == 'hn':
        score += 5
        reasons.append('tech_signal')

    published = _parse_published_at(item.get('published_at', ''))
    if published:
        age_hours = max((_now() - published).total_seconds() / 3600.0, 0.0)
        if age_hours <= 24:
            score += 18
            reasons.append('fresh_24h')
        elif age_hours <= 72:
            score += 10
            reasons.append('fresh_72h')
        elif age_hours <= 168:
            score += 4
            reasons.append('fresh_7d')

    if item.get('domain'):
        score += 4
        reasons.append('has_domain')
    if not item.get('url'):
        score -= 8
        reasons.append('missing_url')

    return max(score, 0), reasons


def _dedupe_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in items:
        key = _clean(item.get('url') or item.get('title')).lower()
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def _collect_items(queries: list[dict[str, str]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    items.extend(_fetch_trends_tr())

    for query_row in queries:
        query = query_row['query']
        query_tokens = set(_tokenize(query))

        for fetcher in (_fetch_google_news, _fetch_reddit, _fetch_hn):
            for item in fetcher(query):
                score, reasons = _score_item(item, query_tokens)
                item['score'] = score
                item['reasons'] = reasons
                item['topic'] = query_row['topic']
                items.append(item)

    return _dedupe_items(items)


def _build_source_candidates(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    scores: dict[str, int] = {}
    topics: dict[str, str] = {}
    examples: dict[str, str] = {}

    for item in items:
        domain = _clean(item.get('domain')).lower()
        if not domain:
            continue
        counts[domain] += 1
        scores[domain] = max(scores.get(domain, 0), int(item.get('score', 0)))
        topics[domain] = _clean(item.get('topic', ''))
        if domain not in examples and item.get('url'):
            examples[domain] = _clean(item.get('url'))

    rows: list[dict[str, Any]] = []
    for domain, count in counts.most_common():
        rows.append({
            'domain': domain,
            'count': count,
            'max_score': scores.get(domain, 0),
            'topic': topics.get(domain, ''),
            'example_url': examples.get(domain, ''),
        })
    return rows


def _build_brief(seeds: list[str], queries: list[dict[str, str]], items: list[dict[str, Any]], candidates: list[dict[str, Any]]) -> str:
    lines = [
        f'=== VELRIX AUTONOMOUS RESEARCH ({datetime.now().strftime('%Y-%m-%d %H:%M')}) ===',
        f'Seed term count : {len(seeds)}',
        f'Query count     : {len(queries)}',
        f'Item count      : {len(items)}',
        f'Source count    : {len(candidates)}',
        '',
        'TOP SEEDS:',
    ]
    for seed in seeds[:10]:
        lines.append(f'- {seed}')

    lines += ['', 'TOP SOURCE CANDIDATES:']
    for row in candidates[:12]:
        lines.append(f"- {row['domain']} | count={row['count']} | score={row['max_score']} | topic={row['topic']}")

    lines += ['', 'TOP ACTIONABLE ITEMS:']
    for item in items[:12]:
        lines.append(f"- [{item.get('feed', '')}] {item.get('title', '')} | {item.get('domain', '')} | score={item.get('score', 0)}")

    return '\n'.join(lines) + '\n'


def main() -> None:
    corpus, term_counts = _collect_local_corpus()
    seeds = _expand_seed_terms(term_counts)
    queries = _build_queries(seeds)
    items = _collect_items(queries)
    candidates = _build_source_candidates(items)

    memory_payload = {
        'generated_at': _now_iso(),
        'seed_terms': seeds,
        'top_terms': [{'term': term, 'count': count} for term, count in term_counts.most_common(20)],
        'top_source_candidates': candidates[:25],
        'item_count': len(items),
        'query_count': len(queries),
        'corpus_sample_count': len(corpus),
    }

    query_payload = {
        'generated_at': _now_iso(),
        'queries': queries,
    }

    watchlist_rows: list[dict[str, Any]] = []
    for item in items:
        watchlist_rows.append({
            'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'feed': item.get('feed', ''),
            'topic': item.get('topic', ''),
            'query': item.get('query', ''),
            'title': item.get('title', ''),
            'url': item.get('url', ''),
            'domain': item.get('domain', ''),
            'score': item.get('score', 0),
            'published_at': item.get('published_at', ''),
            'reasons': ' | '.join(item.get('reasons', [])),
        })

    brief_text = _build_brief(seeds, queries, items, candidates)

    _safe_write_json(OUTPUT_JSON, {
        'generated_at': _now_iso(),
        'memory': memory_payload,
        'watchlist_size': len(watchlist_rows),
    })
    _safe_write_json(MEMORY_FILE, memory_payload)
    _safe_write_json(QUERIES_FILE, query_payload)
    _safe_write_json(SEED_FILE, {'generated_at': _now_iso(), 'seed_terms': seeds})
    OUTPUT_MD.write_text(brief_text, encoding='utf-8')

    _safe_write_csv(
        WATCHLIST_FILE,
        ['generated_at', 'feed', 'topic', 'query', 'title', 'url', 'domain', 'score', 'published_at', 'reasons'],
        watchlist_rows,
    )

    print('=== VELRIX AUTONOMOUS RESEARCH ===')
    print(f'Seed terim sayısı : {len(seeds)}')
    print(f'Sorgu sayısı      : {len(queries)}')
    print(f'Kayıt sayısı      : {len(items)}')
    print(f'Kaynak sayısı     : {len(candidates)}')
    if candidates:
        print(f"En güçlü kaynak   : {candidates[0]['domain']} ({candidates[0]['count']} kayıt)")


if __name__ == '__main__':
    main()
