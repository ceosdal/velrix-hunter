from __future__ import annotations

import csv
import hashlib
import imaplib
import json
import os
import re
import smtplib
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from email.header import decode_header
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote_plus, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE = Path('.')
OUT = BASE / 'product_outputs'
OUT.mkdir(parents=True, exist_ok=True)

PROFILE_FILE = BASE / 'career_profile.json'
QUERIES_FILE = BASE / 'career_queries.json'
BLACKLIST_FILE = BASE / 'career_blacklist.txt'
APPLIED_FILE = OUT / 'career_applied.json'
MEMORY_FILE = OUT / 'career_memory.json'
JOB_FEED_FILE = OUT / 'career_job_feed.json'
QUEUE_FILE = OUT / 'career_job_queue.csv'
PACKETS_FILE = OUT / 'career_application_packets.json'
APPLICATION_LOG = OUT / 'career_application_log.csv'
REPLY_LOG = OUT / 'career_reply_log.csv'
FOLLOWUP_FILE = OUT / 'career_followups.csv'
BRIEF_FILE = OUT / 'career_brief.md'
RESUME_FILE = OUT / 'career_resume_variants.md'

DEFAULT_PROFILE = {
    'candidate_name': 'Ilkay Yildiz',
    'location': 'Turkey / Europe-Istanbul',
    'timezone_offset_hours': 3,
    'remote_only': True,
    'preferred_currencies': ['USD', 'EUR'],
    'salary_preferences': {
        'USD': {'floor': 2500, 'target': 3500, 'ceiling': 5000},
        'EUR': {'floor': 2200, 'target': 3200, 'ceiling': 4600},
    },
    'portfolio_url': 'https://sites.google.com/view/ilkay-yildiz-portfolio/full-page-embed',
    'github_url': 'https://github.com/ceosdal',
    'linkedin_url': '',
    'target_roles': [
        'Frontend Engineer',
        'Full Stack Engineer',
        'Product Engineer',
        'Automation Engineer',
        'AI Automation Engineer',
        'Growth Engineer',
    ],
    'skills': [
        'HTML', 'CSS', 'JavaScript', 'TypeScript', 'React', 'Git', 'GitHub', 'Figma',
        'AI tools', 'PLC', 'TwinCAT', 'Arduino', 'CAD', 'automation', 'workflow design',
    ],
    'strengths': [
        'builds and ships systems quickly',
        'strong product thinking around operations and growth',
        'comfortable with automation, integrations, and iterative delivery',
        'needs a positive remote environment with room to learn English',
    ],
    'bio': (
        'Founder of Velrix AI and Velrix Media. Mechatronics background with software, '
        'automation, product, and growth experience. Strong remote contributor for '
        'engineering and automation-heavy roles.'
    ),
}

DEFAULT_QUERIES = {
    'job_queries': [
        {'label': 'Remote frontend roles', 'query': 'remote frontend engineer react typescript'},
        {'label': 'Remote full stack roles', 'query': 'remote full stack engineer react typescript'},
        {'label': 'Remote product engineer roles', 'query': 'remote product engineer javascript typescript react'},
        {'label': 'Remote automation roles', 'query': 'remote automation engineer workflow automation no-code'},
        {'label': 'Remote AI engineering roles', 'query': 'remote ai automation engineer product engineer'},
        {'label': 'Remote growth roles', 'query': 'remote growth engineer automation product'},
        {'label': 'Remote web developer roles', 'query': 'remote web developer react javascript'},
        {'label': 'Remote platform roles', 'query': 'remote platform engineer react typescript'},
        {'label': 'Remote startup roles', 'query': 'remote startup software engineer react typescript'},
        {'label': 'Remote english-friendly roles', 'query': 'remote english speaking software engineer'},
    ],
    'rules': {
        'require_remote': True,
        'min_score': 72,
        'max_apply_per_run': 8,
        'query_limit': 10,
        'max_results_per_query': 8,
        'prefer_benefits': True,
        'prefer_currency': ['USD', 'EUR'],
    },
    'blacklist_hints': [
        'unpaid', 'volunteer', 'internship', 'commission only', 'on-site only',
        'hybrid only', 'data entry', 'crypto arbitrage', 'get rich quick',
    ],
}

ROLE_HINTS = {
    'frontend': 'frontend engineer',
    'full stack': 'full stack engineer',
    'product': 'product engineer',
    'automation': 'automation engineer',
    'ai': 'ai automation engineer',
    'growth': 'growth engineer',
    'platform': 'platform engineer',
    'web': 'web developer',
}

BENEFIT_HINTS = (
    'laptop', 'equipment', 'gear', 'learning budget', 'education budget', 'health',
    'equity', 'pto', 'vacation', 'remote first', 'distributed team', 'positive culture',
)

REMOTE_HINTS = ('remote', 'anywhere', 'work from home', 'distributed', 'home-based', 'fully remote')
ONSITE_HINTS = ('onsite', 'on-site', 'hybrid', 'office', 'relocation required')
SALARY_HINTS = ('salary', 'compensation', 'pay', 'usd', 'eur', '$', '€')
EMAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')


@dataclass
class CareerJob:
    job_id: str
    company: str
    title: str
    url: str
    apply_url: str
    apply_email: str
    location: str
    remote_mode: str
    currency: str
    salary_hint: str
    source_query: str
    source_title: str
    source_snippet: str
    score: int
    matched_skills: str
    salary_expectation: str
    cv_summary: str
    cover_letter: str
    status: str
    notes: str

    def as_row(self) -> dict[str, Any]:
        return asdict(self)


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


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    rows = rows or [{'empty': 'true'}]
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def token_set(text: Any) -> set[str]:
    return {t for t in re.split(r'[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]+', clean(text).lower()) if len(t) >= 3}


def similarity(a: str, b: str) -> float:
    A, B = token_set(a), token_set(b)
    return len(A & B) / max(1, len(A | B)) if A and B else 0.0


def hash_id(*parts: str) -> str:
    raw = ' | '.join(clean(p).lower() for p in parts if clean(p))
    return hashlib.sha1(raw.encode()).hexdigest()[:16]


def normalize_entry(entry: Any) -> str:
    if isinstance(entry, str):
        return clean(entry)
    if isinstance(entry, dict):
        pieces: list[str] = []
        for key in ('query', 'label'):
            val = clean(entry.get(key))
            if val:
                pieces.append(val)
        for key in ('tags', 'keywords', 'regions', 'countries'):
            value = entry.get(key)
            if isinstance(value, list):
                pieces.extend(clean(item) for item in value if clean(item))
        if not pieces:
            pieces.extend(clean(v) for v in entry.values() if clean(v))
        return clean(' '.join(pieces))
    return clean(entry)


def load_profile() -> dict[str, Any]:
    profile = dict(DEFAULT_PROFILE)
    payload = read_json(PROFILE_FILE, {})
    if isinstance(payload, dict):
        profile.update(payload)
    return profile


def load_queries() -> dict[str, Any]:
    payload = read_json(QUERIES_FILE, {})
    if not isinstance(payload, dict):
        payload = {}

    rules = payload.get('rules') if isinstance(payload.get('rules'), dict) else {}
    blacklist_hints = payload.get('blacklist_hints') if isinstance(payload.get('blacklist_hints'), list) else []
    jobs = payload.get('job_queries') or payload.get('jobs') or DEFAULT_QUERIES['job_queries']
    jobs = [normalize_entry(j) if not isinstance(j, str) else clean(j) for j in jobs]
    jobs = [j for j in jobs if j]

    if not jobs:
        jobs = [normalize_entry(j) for j in DEFAULT_QUERIES['job_queries']]

    return {
        'job_queries': jobs,
        'rules': {**DEFAULT_QUERIES['rules'], **rules},
        'blacklist_hints': [clean(x) for x in (blacklist_hints or DEFAULT_QUERIES['blacklist_hints']) if clean(x)],
    }


def load_blacklist(queries: dict[str, Any]) -> set[str]:
    items = set(queries.get('blacklist_hints', []))
    if BLACKLIST_FILE.exists():
        try:
            for line in BLACKLIST_FILE.read_text(encoding='utf-8').splitlines():
                item = clean(line).lower()
                if item:
                    items.add(item)
        except Exception:
            pass
    return items


def load_applied() -> set[str]:
    payload = read_json(APPLIED_FILE, {})
    applied: set[str] = set()
    if isinstance(payload, dict):
        for item in payload.get('applied_ids', []):
            applied.add(clean(item))
    return applied


def save_applied(applied: set[str]) -> None:
    write_json(APPLIED_FILE, {'generated_at': iso(), 'applied_ids': sorted(applied)})


def load_memory() -> dict[str, Any]:
    payload = read_json(MEMORY_FILE, {})
    if not isinstance(payload, dict):
        payload = {}
    payload.setdefault('recent_jobs', [])
    payload.setdefault('successful_keywords', [])
    payload.setdefault('reply_stats', {})
    return payload


def save_memory(mem: dict[str, Any]) -> None:
    write_json(MEMORY_FILE, mem)


def _extract_result_url(href: str) -> str:
    if not href:
        return ''
    parsed = urlparse(href)
    if parsed.netloc.endswith('duckduckgo.com') and parsed.path.startswith('/l/'):
        q = parse_qs(parsed.query).get('uddg', [''])[0]
        if q:
            return unquote(q)
    return href


def _site_domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
        if host.startswith('www.'):
            host = host[4:]
        return host
    except Exception:
        return ''


def search_duckduckgo(session: requests.Session, query: str, limit: int = 8) -> list[dict[str, str]]:
    search_url = f'https://html.duckduckgo.com/html/?q={quote_plus(query)}'
    try:
        resp = session.get(search_url, timeout=20, allow_redirects=True)
        if resp.status_code >= 400 or not resp.text.strip():
            return []
        soup = BeautifulSoup(resp.text, 'html.parser')
    except Exception:
        return []

    out: list[dict[str, str]] = []
    for item in soup.select('div.result'):
        a = item.select_one('a.result__a')
        if not a:
            continue
        href = _extract_result_url(a.get('href', ''))
        title = clean(a.get_text(' ', strip=True))
        snippet_el = item.select_one('a.result__snippet, div.result__snippet')
        snippet = clean(snippet_el.get_text(' ', strip=True)) if snippet_el else ''
        if href:
            out.append({'title': title, 'url': href, 'snippet': snippet, 'query': query, 'search_url': search_url})
        if len(out) >= limit:
            break
    return out


def guess_remote(text: str) -> str:
    blob = text.lower()
    if any(h in blob for h in REMOTE_HINTS):
        return 'remote'
    if any(h in blob for h in ONSITE_HINTS):
        return 'onsite_or_hybrid'
    return 'unknown'


def guess_currency(text: str, profile: dict[str, Any]) -> str:
    blob = text.lower()
    if '€' in blob or 'eur' in blob or 'euro' in blob:
        return 'EUR'
    if '$' in blob or 'usd' in blob or 'dollar' in blob:
        return 'USD'
    prefs = profile.get('preferred_currencies') or ['USD', 'EUR']
    return prefs[0] if prefs else 'USD'


def guess_company(title: str, url: str) -> str:
    if title:
        parts = re.split(r'\s+[|\-–—]\s+', title)
        if parts:
            return clean(parts[0])[:120]
    domain = _site_domain(url)
    if domain:
        return domain.split('.')[0].replace('-', ' ').title()
    return 'Unknown Company'


def guess_location(text: str) -> str:
    blob = text.lower()
    hints = ['remote', 'turkey', 'istanbul', 'europe', 'european union', 'uk', 'germany', 'netherlands', 'spain', 'france', 'poland']
    for hint in hints:
        if hint in blob:
            return hint.title()
    return ''


def extract_emails(text: str) -> list[str]:
    return sorted({m.group(0).lower() for m in EMAIL_RE.finditer(text or '')})


def extract_apply_links(base_url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, 'html.parser')
    base_domain = _site_domain(base_url)
    links: list[str] = []
    for a in soup.find_all('a', href=True):
        href = a.get('href', '')
        text = clean(a.get_text(' ', strip=True)).lower()
        if not href:
            continue
        if not any(k in href.lower() or k in text for k in ('apply', 'careers', 'jobs', 'submit', 'hire', 'join')):
            continue
        abs_url = urljoin(base_url, href)
        if _site_domain(abs_url) != base_domain:
            continue
        links.append(abs_url)
    deduped: list[str] = []
    seen: set[str] = set()
    for link in links:
        if link in seen:
            continue
        seen.add(link)
        deduped.append(link)
    return deduped[:3]


def build_query_bank(base_queries: list[str]) -> list[str]:
    boosters = [
        'remote', 'USD', 'EUR', 'React', 'TypeScript', 'frontend', 'full stack',
        'product engineer', 'automation engineer', 'AI', 'English', 'benefits',
    ]
    expanded: list[str] = []
    for q in base_queries:
        expanded.append(q)
        for b in boosters:
            expanded.append(f'{q} {b}')
    out: list[str] = []
    seen: set[str] = set()
    for q in expanded:
        key = q.lower().strip()
        if key in seen:
            continue
        seen.add(key)
        out.append(q)
    return out


def score_job(job: dict[str, Any], profile: dict[str, Any], query: str) -> int:
    text = ' '.join([job.get('title', ''), job.get('company', ''), job.get('location', ''), job.get('snippet', ''), query]).lower()
    score = 40

    role_hits = 0
    for role in profile.get('target_roles', []):
        role_hits += 3 if role.lower() in text else 0
    for skill in profile.get('skills', []):
        role_hits += 2 if clean(skill).lower() in text else 0
    score += min(30, role_hits)

    if job.get('remote_mode') == 'remote':
        score += 18
    if profile.get('remote_only') and job.get('remote_mode') != 'remote':
        score -= 20

    currency = job.get('currency', '')
    if currency in (profile.get('preferred_currencies') or []):
        score += 8

    if any(h in text for h in BENEFIT_HINTS):
        score += 5
    if 'english' in text or 'global' in text or 'international' in text:
        score += 4

    if any(h in text for h in ('intern', 'internship', 'volunteer', 'unpaid', 'commission only')):
        score -= 35

    if any(h in text for h in ('senior', 'lead', 'principal')):
        score += 2

    if any(h in text for h in ('on-site only', 'onsite only', 'hybrid only')):
        score -= 25

    return max(0, min(100, score))


def salary_expectation(job: dict[str, Any], profile: dict[str, Any]) -> str:
    currency = job.get('currency') or (profile.get('preferred_currencies') or ['USD'])[0]
    prefs = profile.get('salary_preferences', {})
    band = prefs.get(currency) if isinstance(prefs, dict) else None
    if isinstance(band, dict):
        return f"{currency} {band.get('floor', '')}-{band.get('ceiling', '')} depending on scope, benefits, and level"
    return 'Market-competitive remote compensation depending on scope, benefits, and level'


def build_cv_summary(job: dict[str, Any], profile: dict[str, Any]) -> str:
    focus = ', '.join(profile.get('target_roles', [])[:3])
    skills = ', '.join(profile.get('skills', [])[:8])
    return (
        f"Target role fit: {focus}.\n"
        f"Key skills matched: {skills}.\n"
        f"Remote-ready from {profile.get('location', 'Turkey')} with product and automation experience."
    )


def build_cover_letter(job: dict[str, Any], profile: dict[str, Any], salary_text: str) -> str:
    lines = [
        f"Hi {job.get('company', 'team')},",
        '',
        f"I am applying for {job.get('title', 'this role')}. I build products, automation, and growth systems, and I am comfortable working fully remote from Turkey.",
        '',
        'Why I fit:',
        f"- Experience across {', '.join(profile.get('target_roles', [])[:3])}",
        f"- Strong alignment with {', '.join(profile.get('skills', [])[:8])}",
        '- I value clear communication, fast execution, and measurable outcomes',
        '- I want to grow in a positive English-speaking remote environment',
        '',
        f"Portfolio: {profile.get('portfolio_url', '')}",
        f"GitHub: {profile.get('github_url', '')}",
        f"Salary expectation: {salary_text}",
        '',
        'Best regards,',
        profile.get('candidate_name', 'Ilkay Yildiz'),
    ]
    return '\n'.join(lines)


def classify_role(title: str) -> str:
    blob = title.lower()
    for key, label in ROLE_HINTS.items():
        if key in blob:
            return label
    return 'software engineer'


def parse_job_detail(session: requests.Session, result: dict[str, str], profile: dict[str, Any]) -> dict[str, Any] | None:
    url = result.get('url', '')
    try:
        resp = session.get(url, timeout=20, allow_redirects=True)
        if resp.status_code >= 400 or not resp.text.strip():
            return None
        soup = BeautifulSoup(resp.text, 'html.parser')
    except Exception:
        return None

    page_title = clean(soup.title.get_text(' ', strip=True)) if soup.title else ''
    h1 = clean(soup.find('h1').get_text(' ', strip=True)) if soup.find('h1') else ''
    body_text = clean(soup.get_text(' ', strip=True))
    title = h1 or page_title or clean(result.get('title', ''))
    company = guess_company(title or result.get('title', ''), url)
    remote_mode = guess_remote(' '.join([title, body_text, result.get('snippet', '')]))
    location = guess_location(' '.join([title, body_text, result.get('snippet', '')]))
    currency = guess_currency(' '.join([title, body_text, result.get('snippet', '')]), profile)
    emails = extract_emails(' '.join([body_text, result.get('snippet', '')]))
    apply_links = extract_apply_links(url, resp.text)
    apply_url = apply_links[0] if apply_links else url
    salary_hint = ' '.join([w for w in ('salary', 'compensation') if w in body_text.lower()])
    role = classify_role(title)

    return {
        'company': company,
        'title': title,
        'url': url,
        'apply_url': apply_url,
        'apply_email': emails[0] if emails else '',
        'location': location,
        'remote_mode': remote_mode,
        'currency': currency,
        'salary_hint': salary_hint,
        'source_title': result.get('title', ''),
        'source_snippet': result.get('snippet', ''),
        'role': role,
        'body_text': body_text,
    }


def build_job_records(profile: dict[str, Any], queries: dict[str, Any]) -> list[dict[str, Any]]:
    session = requests.Session()
    session.headers.update({'User-Agent': 'Mozilla/5.0 (Career Autopilot)'})
    query_bank = build_query_bank([clean(q) for q in queries.get('job_queries', []) if clean(q)])
    limit = int(queries.get('rules', {}).get('query_limit', 10))
    per_query = int(queries.get('rules', {}).get('max_results_per_query', 8))
    blacklist = load_blacklist(queries)
    records: list[dict[str, Any]] = []
    seen: set[str] = set()

    for query in query_bank[:limit]:
        results = search_duckduckgo(session, query, per_query)
        for result in results:
            url = result.get('url', '')
            domain = _site_domain(url)
            if not url or not domain:
                continue
            blob = ' '.join([result.get('title', ''), result.get('snippet', ''), url]).lower()
            if any(b in blob for b in blacklist):
                continue
            detail = parse_job_detail(session, result, profile)
            if not detail:
                continue
            jid = hash_id(detail['company'], detail['title'], detail['url'])
            if jid in seen:
                continue
            seen.add(jid)
            records.append({
                'job_id': jid,
                'company': detail['company'],
                'title': detail['title'],
                'url': detail['url'],
                'apply_url': detail['apply_url'],
                'apply_email': detail['apply_email'],
                'location': detail['location'],
                'remote_mode': detail['remote_mode'],
                'currency': detail['currency'],
                'salary_hint': detail['salary_hint'],
                'source_query': query,
                'source_title': detail['source_title'],
                'source_snippet': detail['source_snippet'],
                'role': detail['role'],
            })
    return records


def build_queue(profile: dict[str, Any], queries: dict[str, Any], jobs: list[dict[str, Any]]) -> list[CareerJob]:
    rules = queries.get('rules', {})
    min_score = int(os.environ.get('CAREER_MIN_SCORE', rules.get('min_score', 72)))
    max_apply = int(os.environ.get('CAREER_MAX_APPS_PER_RUN', rules.get('max_apply_per_run', 8)))
    require_remote = str(os.environ.get('CAREER_REQUIRE_REMOTE', str(rules.get('require_remote', True)))).lower() in ('1', 'true', 'yes')

    applied = load_applied()
    mem = load_memory()
    queued: list[CareerJob] = []

    for job in jobs:
        text = ' '.join([job.get('title', ''), job.get('company', ''), job.get('location', ''), job.get('source_snippet', ''), job.get('salary_hint', '')])
        if require_remote and job.get('remote_mode') != 'remote':
            continue
        score = score_job(job, profile, job.get('source_query', ''))
        if score < min_score:
            continue
        if job['job_id'] in applied:
            continue

        salary_text = salary_expectation(job, profile)
        cv_summary = build_cv_summary(job, profile)
        cover_letter = build_cover_letter(job, profile, salary_text)
        skills_hit = [s for s in profile.get('skills', []) if clean(s).lower() in text.lower()]
        status = 'queued'
        notes = 'auto_apply_candidate' if job.get('apply_email') else 'queued_for_manual_endpoint'
        queued.append(CareerJob(
            job_id=job['job_id'],
            company=job.get('company', ''),
            title=job.get('title', ''),
            url=job.get('url', ''),
            apply_url=job.get('apply_url', ''),
            apply_email=job.get('apply_email', ''),
            location=job.get('location', ''),
            remote_mode=job.get('remote_mode', ''),
            currency=job.get('currency', ''),
            salary_hint=job.get('salary_hint', ''),
            source_query=job.get('source_query', ''),
            source_title=job.get('source_title', ''),
            source_snippet=job.get('source_snippet', ''),
            score=score,
            matched_skills=', '.join(skills_hit),
            salary_expectation=salary_text,
            cv_summary=cv_summary,
            cover_letter=cover_letter,
            status=status,
            notes=notes,
        ))

    queued.sort(key=lambda x: (x.score, x.company), reverse=True)
    mem['recent_jobs'] = [q.as_row() for q in queued[:40]]
    save_memory(mem)
    return queued[:max_apply]


def send_application(job: CareerJob, profile: dict[str, Any]) -> tuple[bool, str]:
    smtp_host = os.environ.get('SMTP_HOST', os.environ.get('VELRIX_SMTP_HOST', ''))
    smtp_port = int(os.environ.get('SMTP_PORT', os.environ.get('VELRIX_SMTP_PORT', '587')))
    smtp_user = os.environ.get('EMAIL_USER', os.environ.get('VELRIX_SMTP_USER', ''))
    smtp_pass = os.environ.get('EMAIL_PASS', os.environ.get('VELRIX_SMTP_PASS', ''))

    if not (smtp_host and smtp_user and smtp_pass and job.apply_email):
        return False, 'missing_smtp_or_target_email'

    msg = EmailMessage()
    msg['From'] = f"{profile.get('candidate_name', 'Ilkay Yildiz')} <{smtp_user}>"
    msg['To'] = job.apply_email
    msg['Subject'] = f"Application: {job.title} | {profile.get('candidate_name', 'Ilkay Yildiz')}"
    msg.set_content(job.cover_letter)

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True, 'sent'
    except Exception as exc:
        return False, str(exc)


def track_replies(profile: dict[str, Any]) -> list[dict[str, Any]]:
    imap_host = os.environ.get('IMAP_HOST', os.environ.get('VELRIX_IMAP_HOST', ''))
    imap_port = int(os.environ.get('IMAP_PORT', os.environ.get('VELRIX_IMAP_PORT', '993')))
    imap_user = os.environ.get('IMAP_USER', os.environ.get('VELRIX_IMAP_USER', ''))
    imap_pass = os.environ.get('IMAP_PASS', os.environ.get('VELRIX_IMAP_PASS', ''))

    if not (imap_host and imap_user and imap_pass):
        return []

    rows: list[dict[str, Any]] = []
    try:
        imap = imaplib.IMAP4_SSL(imap_host, imap_port)
        imap.login(imap_user, imap_pass)
        imap.select('INBOX')
        status, data = imap.search(None, 'UNSEEN')
        if status != 'OK':
            return []
        ids = data[0].split()[:80]
        for msg_id in ids:
            status, msg_data = imap.fetch(msg_id, '(RFC822)')
            if status != 'OK' or not msg_data:
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            subject = decode_mime(msg.get('Subject', ''))
            sender = decode_mime(msg.get('From', ''))
            body = extract_body(msg)
            blob = f'{subject} {sender} {body}'.lower()
            label = classify_reply(blob)
            rows.append({
                'received_at': iso(),
                'subject': subject,
                'sender': sender,
                'classification': label,
                'note': body[:240],
            })
        imap.logout()
    except Exception:
        return []

    return rows


def decode_mime(value: str) -> str:
    parts: list[str] = []
    for text, enc in decode_header(value):
        if isinstance(text, bytes):
            parts.append(text.decode(enc or 'utf-8', errors='ignore'))
        else:
            parts.append(str(text))
    return clean(' '.join(parts))


def extract_body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get('Content-Disposition', ''))
            if content_type == 'text/plain' and 'attachment' not in disposition:
                try:
                    return part.get_payload(decode=True).decode(part.get_content_charset() or 'utf-8', errors='ignore')
                except Exception:
                    pass
    try:
        payload = msg.get_payload(decode=True)
        if isinstance(payload, bytes):
            return payload.decode(msg.get_content_charset() or 'utf-8', errors='ignore')
    except Exception:
        pass
    return ''


def classify_reply(blob: str) -> str:
    if any(k in blob for k in ('interview', 'schedule', 'meeting', 'chat', 'assessment', 'test', 'next step')):
        return 'interview_request'
    if any(k in blob for k in ('offer', 'compensation', 'salary', 'contract')):
        return 'offer_or_compensation'
    if any(k in blob for k in ('not moving forward', 'rejected', 'rejection', 'unfortunately', 'another candidate', 'thanks for applying')):
        return 'rejection'
    if any(k in blob for k in ('thank you', 'received', 'we will review', 'we reviewed', 'considering')):
        return 'received'
    if any(k in blob for k in ('screening call', 'availability', 'calendar', 'book a time')):
        return 'scheduler'
    return 'other'


def render_brief(queue: list[CareerJob], replies: list[dict[str, Any]], profile: dict[str, Any]) -> str:
    lines = [
        '# Career Autopilot Brief',
        '',
        f'Generated at: `{iso()}`',
        f'Candidate: **{profile.get("candidate_name", "Ilkay Yildiz")}**',
        f'Queue size: **{len(queue)}**',
        f'Replies captured: **{len(replies)}**',
        '',
        '## Top matches',
    ]
    for job in queue[:12]:
        lines.append(f'- {job.company} | {job.title} | score {job.score} | {job.remote_mode} | {job.currency}')
    lines.append('')
    lines.append('## Reply classifications')
    if replies:
        counts = Counter(r['classification'] for r in replies)
        for k, v in counts.items():
            lines.append(f'- {k}: {v}')
    else:
        lines.append('- no inbox replies detected')
    lines.append('')
    lines.append('## Notes')
    lines.append('- The engine auto-applies only when a contact email exists and the score threshold is met.')
    lines.append('- Non-email jobs stay queued for later enrichment instead of being faked or guessed.')
    lines.append('- Salary text is a truthful recommendation based on the candidate profile and job currency.')
    return '\n'.join(lines) + '\n'


def render_resume_variants(queue: list[CareerJob], profile: dict[str, Any]) -> str:
    lines = ['# Resume / ATS variants', '']
    for job in queue[:8]:
        lines.extend([
            f'## {job.company} | {job.title}',
            job.cv_summary,
            '',
            '### ATS keywords',
            ', '.join(sorted({*token_set(job.title), *token_set(job.company), *token_set(job.source_snippet)}))[:900],
            '',
            '### Salary response',
            job.salary_expectation,
            '',
        ])
    return '\n'.join(lines)


def persist_queue(queue: list[CareerJob]) -> None:
    write_csv(QUEUE_FILE, [q.as_row() for q in queue])
    write_json(PACKETS_FILE, {'generated_at': iso(), 'packets': [q.as_row() for q in queue]})


def persist_logs(app_logs: list[dict[str, Any]], replies: list[dict[str, Any]]) -> None:
    app_fields = ['applied_at', 'job_id', 'company', 'title', 'status', 'http_status', 'target_email', 'error', 'salary_expectation']
    rep_fields = ['received_at', 'subject', 'sender', 'classification', 'note']
    write_csv(APPLICATION_LOG, [{k: row.get(k, '') for k in app_fields} for row in app_logs])
    write_csv(REPLY_LOG, [{k: row.get(k, '') for k in rep_fields} for row in replies])


def build_followups(replies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    followups: list[dict[str, Any]] = []
    for r in replies:
        if r['classification'] in ('interview_request', 'scheduler', 'offer_or_compensation'):
            followups.append({
                'due_date': (now() + timedelta(days=1)).strftime('%Y-%m-%d'),
                'subject': r.get('subject', ''),
                'sender': r.get('sender', ''),
                'action': 'reply_or_prepare',
                'priority': 'high',
            })
    write_csv(FOLLOWUP_FILE, followups)
    return followups


def main() -> None:
    profile = load_profile()
    queries = load_queries()
    jobs = build_job_records(profile, queries)
    queue = build_queue(profile, queries, jobs)

    applied = load_applied()
    app_logs: list[dict[str, Any]] = []
    auto_apply = str(os.environ.get('CAREER_AUTO_APPLY', '1')).lower() in ('1', 'true', 'yes')
    dry_run = str(os.environ.get('CAREER_DRY_RUN', '0')).lower() in ('1', 'true', 'yes')

    for job in queue:
        status = 'queued'
        http_status = 0
        error = ''
        if auto_apply and not dry_run and job.apply_email:
            ok, msg = send_application(job, profile)
            if ok:
                status = 'applied'
                applied.add(job.job_id)
            else:
                status = 'failed'
                error = msg
        app_logs.append({
            'applied_at': iso(),
            'job_id': job.job_id,
            'company': job.company,
            'title': job.title,
            'status': status,
            'http_status': http_status,
            'target_email': job.apply_email,
            'error': error,
            'salary_expectation': job.salary_expectation,
        })
        job.status = status

    save_applied(applied)
    replies = track_replies(profile)
    followups = build_followups(replies)

    write_json(JOB_FEED_FILE, {'generated_at': iso(), 'jobs': jobs})
    persist_queue(queue)
    persist_logs(app_logs, replies)
    write_text(BRIEF_FILE, render_brief(queue, replies, profile))
    write_text(RESUME_FILE, render_resume_variants(queue, profile))
    write_json(MEMORY_FILE, {
        'generated_at': iso(),
        'recent_jobs': [j.as_row() for j in queue[:40]],
        'applied_ids': sorted(applied),
        'reply_stats': dict(Counter(r['classification'] for r in replies)),
        'followups': followups,
    })

    print(f'[career-autopilot] jobs={len(jobs)} queue={len(queue)} applied={sum(1 for r in app_logs if r["status"] == "applied")} replies={len(replies)}')


if __name__ == '__main__':
    main()
