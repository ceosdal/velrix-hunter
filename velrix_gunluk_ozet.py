import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "product_outputs"
OUT.mkdir(parents=True, exist_ok=True)

LEADS_CSV = ROOT / "leads_ready.csv"
TR_CSV = ROOT / "tr_suppliers_clean.csv"
OUTBOX_DIR = ROOT / "outbox_eml"

WA_PATH = OUT / "velrix_gunluk_whatsapp.txt"
MD_PATH = OUT / "velrix_onay_listesi.md"
SEEN_PATH = OUT / "velrix_gunluk_seen.json"

MAX_DAILY = 15

BAD_DOMAINS = (
    "bing.com", "google.com", "prnewswire.com", "go4worldbusiness.com",
    "pcbdirectory.com", "mtdcnc.com", "wikipedia.org", "youtube.com",
    "linkedin.com", "facebook.com", "instagram.com", "x.com", "twitter.com",
)


def load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


def pick(row: dict, keys: tuple[str, ...], default: str = "") -> str:
    for k in keys:
        v = row.get(k)
        if v not in (None, ""):
            return str(v).strip()
    low = {str(k).strip().lower(): v for k, v in row.items() if k}
    for k in keys:
        v = low.get(k.lower())
        if v not in (None, ""):
            return str(v).strip()
    return default


def make_id(company: str, email: str, site: str) -> str:
    raw = f"{company.lower()}|{email.lower()}|{site.lower()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def load_seen() -> set[str]:
    if SEEN_PATH.exists():
        try:
            data = json.loads(SEEN_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return set(str(x) for x in data)
        except Exception:
            pass
    return set()


def main() -> None:
    leads = load_csv(LEADS_CSV)
    tr_suppliers = load_csv(TR_CSV)
    eml_files = sorted(OUTBOX_DIR.glob("*.eml")) if OUTBOX_DIR.exists() else []
    seen = load_seen()

    fresh_leads = []
    for row in leads:
        company = pick(row, ("company", "company_name", "name", "organization"), "")
        email = pick(row, ("email", "contact_email", "mail"), "")
        site = pick(row, ("website", "url", "domain", "site"), "")
        country = pick(row, ("country", "location", "region"), "Global")
        blob_dom = f"{company} {email} {site}".lower()
        if any(b in blob_dom for b in BAD_DOMAINS):
            continue
        if not (company or email or site):
            continue
        lid = make_id(company, email, site)
        fresh_leads.append({
            "id": lid,
            "company": company or site or email,
            "email": email,
            "site": site,
            "country": country,
            "is_new": lid not in seen,
        })

    fresh_leads.sort(key=lambda x: (x["is_new"], bool(x["email"])), reverse=True)
    selected = fresh_leads[:MAX_DAILY]
    for s in selected:
        seen.add(s["id"])
    SEEN_PATH.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")

    today = datetime.now().strftime("%d.%m.%Y %H:%M")
    wa_lines = [
        f"Velrix Hunter — Günlük Satış & Outreach Özeti ({today})",
        f"Hazır Lead: {len(leads)} (temiz: {len(fresh_leads)}) | TR Tedarikçi: {len(tr_suppliers)} | Hazır .eml: {len(eml_files)}",
        "",
        "--- BUGÜN ULAŞILACAK İLK 15 LEAD ---",
    ]
    for i, item in enumerate(selected, 1):
        tag = "[YENİ] " if item["is_new"] else ""
        contact = item["email"] or item["site"] or "-"
        wa_lines.append(f"{i}) {tag}{item['company']} ({item['country']}) — {contact}")

    if tr_suppliers:
        wa_lines.append("")
        wa_lines.append("--- TÜRKİYE TEMİZ TEDARİKÇİLER ---")
        for i, row in enumerate(tr_suppliers[:12], 1):
            comp = pick(row, ("candidate_name", "company", "company_name", "name"), "Firma")
            src = pick(row, ("source",), "")
            link = pick(row, ("link", "url", "website"), "-")
            src_lbl = f" ({src})" if src else ""
            wa_lines.append(f"{i}) {comp}{src_lbl} — {link}")

    md_lines = [
        f"# Velrix Hunter — Günlük Onay & Outreach Listesi ({today})",
        "",
        f"- **Toplam hazır lead:** {len(leads)} (dizin/gürültü hariç: **{len(fresh_leads)}**)",
        f"- **Temiz TR tedarikçi:** {len(tr_suppliers)}",
        f"- **Hazır `.eml` taslak:** {len(eml_files)}",
        "",
        "## Bugünkü Öncelikli 15 Lead",
        "| Durum | Şirket | Ülke | İletişim / Web |",
        "|---|---|---|---|",
    ]
    for item in selected:
        badge = "🆕 Yeni" if item["is_new"] else "Görüldü"
        contact = item["email"] or item["site"] or "-"
        md_lines.append(f"| {badge} | {item['company']} | {item['country']} | {contact} |")

    if tr_suppliers:
        md_lines.extend([
            "",
            "## Türkiye Temiz Tedarikçiler",
            "| Firma | Kaynak | Link |",
            "|---|---|---|",
        ])
        for row in tr_suppliers[:12]:
            comp = pick(row, ("candidate_name", "company", "name"), "Firma")
            src = pick(row, ("source",), "-")
            link = pick(row, ("link", "url", "website"), "")
            link_md = f"[Aç]({link})" if link else "-"
            md_lines.append(f"| {comp} | {src} | {link_md} |")

    WA_PATH.write_text("\n".join(wa_lines).strip() + "\n", encoding="utf-8")
    MD_PATH.write_text("\n".join(md_lines).strip() + "\n", encoding="utf-8")
    print(f"[velrix_ozet] leads={len(leads)} clean={len(fresh_leads)} tr={len(tr_suppliers)} eml={len(eml_files)} selected={len(selected)}")


if __name__ == "__main__":
    main()
