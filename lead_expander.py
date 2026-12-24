from __future__ import annotations

import csv
import json
import os
import random
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote_plus, unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

BASE_DIR = Path(".")
OUTPUT_DIR = BASE_DIR / "product_outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

BUYERS_CSV = BASE_DIR / "buyers.csv"
SUPPLIERS_CSV = BASE_DIR / "suppliers.csv"
POOL_JSON = OUTPUT_DIR / "lead_pool.json"
REPORT_MD = OUTPUT_DIR / "lead_expander_report.md"

LEAD_QUERIES_FILE = BASE_DIR / "lead_queries.json"
BLACKLIST_FILE = BASE_DIR / "lead_blacklist.txt"

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)
TIMEOUT = int(os.environ.get("VELRIX_LEAD_TIMEOUT", "18"))
MAX_RESULTS_PER_QUERY = int(os.environ.get("VELRIX_LEAD_RESULTS_PER_QUERY", "8"))
MIN_TARGET_ROWS = int(os.environ.get("VELRIX_LEAD_MIN_ROWS", "50"))
MAX_TARGET_ROWS = int(os.environ.get("VELRIX_LEAD_MAX_ROWS", "120"))
SLEEP_SECONDS = float(os.environ.get("VELRIX_LEAD_SLEEP_SECONDS", "0.8"))

DEFAULT_BUYER_QUERIES = [
    "industrial buyer procurement contact Europe",
    "manufacturing company purchasing manager contact",
    "factory sourcing manager rfq contact",
    "automotive procurement contact Europe",
    "electronics manufacturer procurement contact",
    "medical device manufacturer sourcing contact",
    "food processing plant procurement contact",
    "packaging company supplier request contact",
]

DEFAULT_SUPPLIER_QUERIES = [
    "Turkey manufacturer contact industrial",
    "Turkish exporter manufacturer contact",
    "CNC machining manufacturer Turkey contact",
    "sheet metal manufacturer Turkey contact",
    "industrial supplier Turkey contact",
    "automotive parts manufacturer Turkey contact",
    "electronics contract manufacturer Turkey contact",
    "packaging manufacturer Turkey contact",
]

BUYER_BOOSTERS = [
    "RFQ",
    "procurement",
    "purchasing",
    "supplier request",
    "factory",
    "plant",
]

SUPPLIER_BOOSTERS = [
    "manufacturer",
    "exporter",
    "factory",
    "supplier",
    "production",
    "OEM",
]

COUNTRY_HINTS = {
    "turkey": "Turkey",
    "türkiye": "Turkey",
    "germany": "Germany",
    "france": "France",
    "italy": "Italy",
    "spain": "Spain",
    "poland": "Poland",
    "romania": "Romania",
    "bulgaria": "Bulgaria",
    "netherlands": "Netherlands",
    "belgium": "Belgium",
    "austria": "Austria",
    "switzerland": "Switzerland",
    "czech": "Czech Republic",
    "slovakia": "Slovakia",
    "hungary": "Hungary",
    "uk": "United Kingdom",
    "united kingdom": "United Kingdom",
    "usa": "United States",
    "united states": "United States",
    "usa/": "United States",
    "portugal": "Portugal",
}

CATEGORY_HINTS = {
    "cnc": "CNC machining",
    "sheet metal": "Sheet metal",
    "metal": "Metal fabrication",
    "packaging": "Packaging",
    "electronics": "Electronics",
    "automotive": "Automotive",
    "medical": "Medical devices",
    "food": "Food processing",
    "textile": "Textile",
    "plastics": "Plastics",
    "injection": "Injection molding",
    "machining": "Machining",
    "manufacturer": "Manufacturing",
    "factory": "Factory",
    "supplier": "Supplier",
    "industrial": "Industrial",
}

CONTACT_HINTS = ("contact", "about", "iletisim", "iletişim", "reach", "impressum", "company", "kurumsal")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")


@dataclass
class LeadRecord:
    company: str
    website: str
    email: str
    contact_page: str
    country: str
    city: str
    category: str
    lead_type: str
    source_query: str
    source_url: str
    confidence: int
    notes: str

    def as_row(self) -> dict[str, Any]:
        return asdict(self)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _safe_read_text(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        try:
            return path.read_text(encoding="utf-8-sig")
        except Exception:
            return ""


def _safe_read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            return default


def _safe_write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _safe_write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = [
        "company",
        "website",
        "email",
        "contact_page",
        "country",
        "city",
        "category",
        "lead_type",
        "source_query",
        "source_url",
        "confidence",
        "notes",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _safe_write_md(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _normalize_entry(entry: Any) -> str:
    if isinstance(entry, str):
        return _clean(entry)
    if isinstance(entry, dict):
        parts: list[str] = []
        for key in ("query", "label"):
            value = _clean(entry.get(key))
            if value:
                parts.append(value)
        for key in ("countries", "regions", "keywords"):
            value = entry.get(key)
            if isinstance(value, list):
                parts.extend(_clean(item) for item in value if _clean(item))
        if not parts:
            parts.extend(_clean(v) for v in entry.values() if _clean(v))
        return _clean(" ".join(parts))
    return _clean(entry)


def _load_query_config() -> dict[str, Any]:
    payload = _safe_read_json(LEAD_QUERIES_FILE, {})
    if not isinstance(payload, dict):
        payload = {}

    buyers_raw = payload.get("buyer_queries") or payload.get("buyers") or []
    suppliers_raw = payload.get("supplier_queries") or payload.get("suppliers") or []
    rules = payload.get("rules") if isinstance(payload.get("rules"), dict) else {}
    blacklist_hints = payload.get("blacklist_hints") if isinstance(payload.get("blacklist_hints"), list) else []

    buyers = [q for q in (_normalize_entry(item) for item in buyers_raw) if q]
    suppliers = [q for q in (_normalize_entry(item) for item in suppliers_raw) if q]

    if not buyers:
        buyers = list(DEFAULT_BUYER_QUERIES)
    if not suppliers:
        suppliers = list(DEFAULT_SUPPLIER_QUERIES)

    return {
        "buyers": buyers,
        "suppliers": suppliers,
        "rules": rules,
        "blacklist_hints": [str(x).strip().lower() for x in blacklist_hints if str(x).strip()],
    }


def _load_blacklist(extra_hints: list[str] | None = None) -> set[str]:
    hints: set[str] = set()
    if BLACKLIST_FILE.exists():
        try:
            hints.update(
                line.strip().lower()
                for line in BLACKLIST_FILE.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
        except Exception:
            pass
    for item in extra_hints or []:
        value = str(item).strip().lower()
        if value:
            hints.add(value)
    return hints


def _expand_queries(base_queries: list[str], boosters: list[str]) -> list[str]:
    expanded: list[str] = []
    for q in base_queries:
        q = _clean(q)
        if not q:
            continue
        expanded.append(q)
        for booster in boosters:
            expanded.append(f"{q} {booster}")
    seen: set[str] = set()
    out: list[str] = []
    for q in expanded:
        key = q.lower().strip()
        if key in seen:
            continue
        seen.add(key)
        out.append(q)
    return out


def _http() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    return session


def _fetch_html(session: requests.Session, url: str) -> tuple[str, str]:
    try:
        resp = session.get(url, timeout=TIMEOUT, allow_redirects=True)
        if resp.status_code >= 400:
            return "", url
        resp.encoding = resp.encoding or "utf-8"
        return resp.text, resp.url
    except Exception:
        return "", url


def _extract_result_url(href: str) -> str:
    if not href:
        return ""
    parsed = urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        q = parse_qs(parsed.query).get("uddg", [""])[0]
        if q:
            return unquote(q)
    return href


def _search_duckduckgo(session: requests.Session, query: str, limit: int = MAX_RESULTS_PER_QUERY) -> list[dict[str, str]]:
    search_url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    html, final_url = _fetch_html(session, search_url)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    results: list[dict[str, str]] = []
    for item in soup.select("div.result"):
        a = item.select_one("a.result__a")
        if not a:
            continue
        href = _extract_result_url(a.get("href", ""))
        title = _clean(a.get_text(" ", strip=True))
        snippet_el = item.select_one("a.result__snippet, div.result__snippet")
        snippet = _clean(snippet_el.get_text(" ", strip=True)) if snippet_el else ""
        if href:
            results.append({"title": title, "url": href, "snippet": snippet, "query": query, "search_url": final_url})
        if len(results) >= limit:
            break
    return results


def _site_domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def _domain_matches_blacklist(domain: str, blacklist: set[str]) -> bool:
    if not domain:
        return True
    if domain in blacklist:
        return True
    return any(block in domain for block in blacklist if block)


def _guess_company_from_title(title: str, domain: str) -> str:
    if title:
        parts = re.split(r"\s+[|\-–—]\s+", title)
        if parts:
            return _clean(parts[0])[:120]
    if domain:
        return domain.split(".")[0].replace("-", " ").title()
    return "Unknown Company"


def _guess_country(text: str, query: str) -> str:
    blob = f"{query} {text}".lower()
    for needle, country in COUNTRY_HINTS.items():
        if needle in blob:
            return country
    return ""


def _guess_city(text: str) -> str:
    city_hints = [
        "istanbul", "ankara", "bursa", "izmir", "kocaeli", "konya", "samsun",
        "adana", "gaziantep", "madrid", "berlin", "paris", "milan", "warsaw",
    ]
    blob = text.lower()
    for city in city_hints:
        if city in blob:
            return city.title()
    return ""


def _guess_category(text: str, query: str) -> str:
    blob = f"{query} {text}".lower()
    for needle, label in CATEGORY_HINTS.items():
        if needle in blob:
            return label
    return "Industrial"


def _extract_emails(text: str) -> list[str]:
    emails = {m.group(0).lower() for m in EMAIL_RE.finditer(text or "")}
    return sorted(emails)


def _extract_contact_links(base_url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    base_domain = _site_domain(base_url)
    links: list[str] = []
    for a in soup.find_all("a", href=True):
        href = a.get("href", "")
        text = _clean(a.get_text(" ", strip=True)).lower()
        if not href:
            continue
        if not any(h in href.lower() or h in text for h in CONTACT_HINTS):
            continue
        absolute = urljoin(base_url, href)
        if _site_domain(absolute) != base_domain:
            continue
        links.append(absolute)
    deduped: list[str] = []
    seen: set[str] = set()
    for link in links:
        if link in seen:
            continue
        seen.add(link)
        deduped.append(link)
    return deduped[:3]


def _score(confidence_seed: int, has_email: bool, has_contact_page: bool, has_country: bool, has_city: bool) -> int:
    score = confidence_seed
    if has_email:
        score += 20
    if has_contact_page:
        score += 10
    if has_country:
        score += 8
    if has_city:
        score += 6
    return min(score, 100)


def _build_rows(lead_type: str, queries: list[str], blacklist: set[str], per_query_limit: int) -> list[LeadRecord]:
    session = _http()
    discovered: list[LeadRecord] = []
    seen_domains: set[str] = set()

    for query in queries:
        results = _search_duckduckgo(session, query, limit=per_query_limit)
        if not results:
            time.sleep(random.uniform(0.2, 0.6))
            continue

        for result in results:
            url = result.get("url", "")
            domain = _site_domain(url)
            if not domain or _domain_matches_blacklist(domain, blacklist):
                continue
            if domain in seen_domains:
                continue

            homepage_html, homepage_url = _fetch_html(session, url)
            if not homepage_html:
                continue

            soup = BeautifulSoup(homepage_html, "html.parser")
            title = _clean(soup.title.get_text(" ", strip=True)) if soup.title else ""
            text = _clean(soup.get_text(" ", strip=True))
            company = _guess_company_from_title(title or result.get("title", ""), domain)
            emails = _extract_emails(homepage_html + "\n" + text)
            contact_links = _extract_contact_links(homepage_url, homepage_html)

            if not emails and contact_links:
                for contact_url in contact_links:
                    contact_html, _ = _fetch_html(session, contact_url)
                    if contact_html:
                        emails.extend(_extract_emails(contact_html))
                        text += " \n" + _clean(BeautifulSoup(contact_html, "html.parser").get_text(" ", strip=True))
                        if emails:
                            break

            country = _guess_country(text, query)
            city = _guess_city(text)
            category = _guess_category(text + " " + result.get("snippet", ""), query)
            notes = result.get("snippet", "") or "public web discovery"
            confidence_seed = 40
            if "manufacturer" in query.lower() or "supplier" in query.lower():
                confidence_seed += 8
            if "buyer" in query.lower() or "procurement" in query.lower() or "rfq" in query.lower():
                confidence_seed += 8
            if title:
                confidence_seed += 5
            if result.get("snippet"):
                confidence_seed += 4

            has_contact_page = bool(contact_links)
            has_country = bool(country)
            has_city = bool(city)
            discovered.append(
                LeadRecord(
                    company=company,
                    website=homepage_url,
                    email=emails[0] if emails else "",
                    contact_page=contact_links[0] if contact_links else "",
                    country=country,
                    city=city,
                    category=category,
                    lead_type=lead_type,
                    source_query=query,
                    source_url=result.get("url", ""),
                    confidence=_score(confidence_seed, bool(emails), has_contact_page, has_country, has_city),
                    notes=notes[:240],
                )
            )
            seen_domains.add(domain)
            if len(discovered) >= MAX_TARGET_ROWS:
                break

        if len(discovered) >= MAX_TARGET_ROWS:
            break
        time.sleep(SLEEP_SECONDS)

    discovered.sort(key=lambda row: row.confidence, reverse=True)
    return discovered


def _ensure_minimum(rows: list[LeadRecord], fallback_query: str, lead_type: str, blacklist: set[str], per_query_limit: int, target_rows: int) -> list[LeadRecord]:
    if len(rows) >= target_rows:
        return rows
    session = _http()
    extra_queries = [
        f"{fallback_query} manufacturer contact",
        f"{fallback_query} supplier contact",
        f"{fallback_query} procurement contact",
        f"{fallback_query} export contact",
    ]
    for query in extra_queries:
        for result in _search_duckduckgo(session, query, limit=per_query_limit):
            url = result.get("url", "")
            domain = _site_domain(url)
            if not domain or _domain_matches_blacklist(domain, blacklist) or any(r.website and _site_domain(r.website) == domain for r in rows):
                continue
            homepage_html, homepage_url = _fetch_html(session, url)
            if not homepage_html:
                continue
            soup = BeautifulSoup(homepage_html, "html.parser")
            title = _clean(soup.title.get_text(" ", strip=True)) if soup.title else ""
            text = _clean(soup.get_text(" ", strip=True))
            emails = _extract_emails(homepage_html + "\n" + text)
            contact_links = _extract_contact_links(homepage_url, homepage_html)
            country = _guess_country(text, query)
            city = _guess_city(text)
            category = _guess_category(text, query)
            rows.append(
                LeadRecord(
                    company=_guess_company_from_title(title or result.get("title", ""), domain),
                    website=homepage_url,
                    email=emails[0] if emails else "",
                    contact_page=contact_links[0] if contact_links else "",
                    country=country,
                    city=city,
                    category=category,
                    lead_type=lead_type,
                    source_query=query,
                    source_url=result.get("url", ""),
                    confidence=_score(45, bool(emails), bool(contact_links), bool(country), bool(city)),
                    notes=(result.get("snippet", "") or "public web discovery")[:240],
                )
            )
            if len(rows) >= target_rows:
                return rows
            time.sleep(SLEEP_SECONDS)
    rows.sort(key=lambda row: row.confidence, reverse=True)
    return rows


def _to_rows(records: list[LeadRecord]) -> list[dict[str, Any]]:
    rows = [r.as_row() for r in records]
    rows.sort(key=lambda r: (int(r.get("confidence", 0) or 0), r.get("company", "")), reverse=True)
    return rows[:MAX_TARGET_ROWS]


def _render_report(buyers: list[dict[str, Any]], suppliers: list[dict[str, Any]]) -> str:
    lines = [
        "# Lead Expander Report",
        "",
        f"Generated at: `{_now_iso()}`",
        "",
        f"Buyers found: **{len(buyers)}**",
        f"Suppliers found: **{len(suppliers)}**",
        "",
        "## Top buyers",
    ]
    for row in buyers[:20]:
        lines.append(f"- {row.get('company', '')} | {row.get('website', '')} | {row.get('email', '')} | {row.get('confidence', '')}")
    lines.append("")
    lines.append("## Top suppliers")
    for row in suppliers[:20]:
        lines.append(f"- {row.get('company', '')} | {row.get('website', '')} | {row.get('email', '')} | {row.get('confidence', '')}")
    lines.append("")
    lines.append("## Notes")
    lines.append("- This file is generated from public web discovery and should be reviewed before outreach.")
    lines.append("- Add or edit `lead_queries.json` to steer future expansion.")
    return "\n".join(lines) + "\n"


def main() -> None:
    config = _load_query_config()
    blacklist = _load_blacklist(config.get("blacklist_hints", []))
    rules = config.get("rules", {}) if isinstance(config.get("rules"), dict) else {}

    target_buyers = max(MIN_TARGET_ROWS, int(rules.get("min_buyers", MIN_TARGET_ROWS) or MIN_TARGET_ROWS))
    target_suppliers = max(MIN_TARGET_ROWS, int(rules.get("min_suppliers", MIN_TARGET_ROWS) or MIN_TARGET_ROWS))
    per_query_limit = min(MAX_RESULTS_PER_QUERY, int(rules.get("max_results_per_query", MAX_RESULTS_PER_QUERY) or MAX_RESULTS_PER_QUERY))

    buyer_queries = _expand_queries(config["buyers"], BUYER_BOOSTERS)
    supplier_queries = _expand_queries(config["suppliers"], SUPPLIER_BOOSTERS)

    buyers = _build_rows("buyer", buyer_queries, blacklist, per_query_limit)
    suppliers = _build_rows("supplier", supplier_queries, blacklist, per_query_limit)

    if len(buyers) < target_buyers:
        buyers = _ensure_minimum(buyers, "industrial buyer procurement", "buyer", blacklist, per_query_limit, target_buyers)
    if len(suppliers) < target_suppliers:
        suppliers = _ensure_minimum(suppliers, "industrial manufacturer Turkey", "supplier", blacklist, per_query_limit, target_suppliers)

    buyer_rows = _to_rows(buyers)
    supplier_rows = _to_rows(suppliers)

    _safe_write_csv(BUYERS_CSV, buyer_rows)
    _safe_write_csv(SUPPLIERS_CSV, supplier_rows)
    _safe_write_json(
        POOL_JSON,
        {
            "generated_at": _now_iso(),
            "buyers_count": len(buyer_rows),
            "suppliers_count": len(supplier_rows),
            "buyers": buyer_rows,
            "suppliers": supplier_rows,
        },
    )
    _safe_write_md(REPORT_MD, _render_report(buyer_rows, supplier_rows))

    print(f"[lead-expander] buyers={len(buyer_rows)} suppliers={len(supplier_rows)}")
    print(f"[lead-expander] wrote: {BUYERS_CSV}, {SUPPLIERS_CSV}, {POOL_JSON}, {REPORT_MD}")


if __name__ == "__main__":
    main()
