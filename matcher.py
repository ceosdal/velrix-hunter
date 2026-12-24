import csv
import os
import re
from datetime import datetime

LEADS_FILE = "leads_ready.csv"
SUPPLIERS_FILE = "suppliers.csv"
OUTPUT_FILE = "matches_ready.csv"

EXTRA_BLOCK_DOMAINS = {
    "sinbo-machining.com",
    "go4worldbusiness.com",
    "pcbassemblage.com",
    "wellpcb.net",
    "tshspices.com",
    "bing.com",
    "prnewswire.com",
    "mtdcnc.com",
}

# Bilinen domainler için temiz, insan eliyle yazılmış firma adı ve odak haritası
COMPANY_OVERRIDES = {
    "cwmengineering.co.uk": ("Cwm Engineering", "precision CNC machining"),
    "fredriksons.se": ("Fredriksons", "precision CNC machining and milling"),
    "lebus-germany.com": ("Lebus Germany", "heavy-duty mechanical and CNC engineering"),
    "hestrateknik.se": ("Hestra Teknik", "CNC machining and industrial manufacturing"),
    "claro.co.uk": ("Claro Precision", "subcontract machining"),
    "auto-tehnika.fr": ("Auto-Tehnika", "CNC manufacturing"),
    "precisionindparts.fr": ("Precision Ind Parts", "precision machined components"),
}


def _first_non_empty(row, *keys):
    for key in keys:
        value = (row.get(key) or "").strip()
        if value:
            return value
    return ""


def _to_int(value, default=14):
    raw = str(value or "").strip()
    if not raw:
        return default
    m = re.search(r"\d+", raw)
    if not m:
        return default
    try:
        return int(m.group(0))
    except ValueError:
        return default


def _supplier_name(supplier):
    return _first_non_empty(supplier, "company_name", "company", "name", "supplier_name") or "Unknown Supplier"


def _supplier_region(supplier):
    return _first_non_empty(supplier, "city", "region", "location", "hub") or "Türkiye"


def _supplier_capabilities(supplier):
    return _first_non_empty(supplier, "capabilities", "detected_capabilities", "focus_area", "description")


def _supplier_certifications(supplier):
    return _first_non_empty(supplier, "certifications", "certification", "certs") or "TO_VERIFY"


def _supplier_commission_pct(supplier):
    return _first_non_empty(supplier, "commission_rate_pct", "commission_pct", "commission") or "0"


def _supplier_lead_time_days(supplier):
    return _to_int(_first_non_empty(supplier, "lead_time_days", "lead_time", "turnaround_days", "delivery_days"), 14)


def _supplier_capacity_status(supplier):
    raw = _first_non_empty(supplier, "capacity_status", "status", "partner_send_status")
    if not raw:
        return "OPEN"
    raw = raw.strip().upper()
    if raw in {"READY_TO_PARTNER", "READY", "AVAILABLE", "ACTIVE", "OPEN", "YES", "OK"}:
        return "OPEN"
    return raw


def load_previous_sent():
    sent_map = {}
    if not os.path.exists(OUTPUT_FILE):
        return sent_map
    with open(OUTPUT_FILE, "r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            email = (r.get("buyer_email") or "").strip().lower()
            if email and (r.get("send_status") or "").upper() == "SENT":
                sent_map[email] = {
                    "send_status": "SENT",
                    "sent_at": r.get("sent_at", ""),
                    "followup_stage": r.get("followup_stage", "0"),
                    "last_followup_at": r.get("last_followup_at", ""),
                    "reply_status": r.get("reply_status", ""),
                }
    return sent_map


def clean_company_name(raw_name, domain):
    if domain in COMPANY_OVERRIDES:
        return COMPANY_OVERRIDES[domain]
    # Tire veya birleşik kelimeleri temizle
    name = (raw_name or "").replace("-", " ").replace("_", " ").strip()
    if name:
        name = " ".join(w.capitalize() for w in name.split())
    else:
        name = domain.split(".")[0].capitalize()
    return name, "precision manufacturing"


def tokenize(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def score_match(lead, supplier):
    score = 0
    reasons = []
    capacity_status = _supplier_capacity_status(supplier)
    if capacity_status not in {"OPEN", "AVAILABLE", "READY_TO_PARTNER"}:
        return 0, [f"Kapasite durumu kapalı ({capacity_status})"]

    lead_text = f"{lead.get('signal_title', '')} {lead.get('company', '')} {lead.get('domain', '')} {lead.get('country', '')}"
    lead_tokens = tokenize(lead_text)
    cap_tokens = tokenize(_supplier_capabilities(supplier))

    overlap = sorted(lead_tokens.intersection(cap_tokens))
    if overlap:
        score += min(len(overlap) * 18, 54)
        reasons.append(f"Teknik eşleşme: {', '.join(overlap[:5])}")
    else:
        score += 12
        reasons.append("Genel sanayi uyumu")

    certs = _supplier_certifications(supplier).upper()
    if "ISO 9001" in certs:
        score += 18
        reasons.append("ISO 9001 onaylı")
    if "AS9100" in certs and any(k in lead_tokens for k in ("optics", "aerospace", "defense", "mynaric")):
        score += 15
        reasons.append("AS9100 kritik sektör bonusu")

    email = (lead.get("email_found") or "").lower()
    if email.startswith(("procurement", "purchasing", "sourcing", "einkauf", "supply")):
        score += 15
        reasons.append("Doğrudan satın alma kutusu")
    elif email:
        score += 10
        reasons.append("Kurumsal mail doğrulanmış")

    lead_country = (lead.get("country") or "").strip().lower()
    supplier_region = _supplier_region(supplier).lower()
    if lead_country and supplier_region and any(x in supplier_region for x in ("turkiye", "türkiye", "kocaeli", "istanbul", "europe")):
        score += 5
        reasons.append(f"Bölgesel avantaj ({supplier_region})")

    lead_time_days = _supplier_lead_time_days(supplier)
    if lead_time_days <= 7:
        score += 15
        reasons.append(f"Çok hızlı teslim ({lead_time_days} gün)")
    elif lead_time_days <= 14:
        score += 10
        reasons.append(f"Hızlı teslim ({lead_time_days} gün)")

    return min(score, 100), reasons


def build_personalized_email(lead, supplier):
    domain = (lead.get("domain") or "").strip().lower()
    country = (lead.get("country") or "Europe").strip()
    company_clean, focus_area = clean_company_name(lead.get("company", ""), domain)

    certs = _supplier_certifications(supplier)
    lead_time = _supplier_lead_time_days(supplier)
    region = _supplier_region(supplier)

    # Ülkeye/bölgeye göre doğal açılış
    if country == "UK":
        region_phrase = "in the UK"
    elif country in ("Sweden", "Netherlands", "France", "Germany"):
        region_phrase = f"in {country}"
    else:
        region_phrase = "in Europe"

    subject = f"Backup {certs.split(',')[0].strip()} capacity for {company_clean} ({focus_area})"
    body = f"""Hi {company_clean} team,

I came across your {focus_area} work {region_phrase} and wanted to reach out briefly—not with a generic sales pitch, just to see if you ever need a reliable backup partner during peak demand or tight lead times.

We operate Velrix AI from {region}, Türkiye, where we match European engineering teams with pre-vetted, {certs} certified shops that have open prototype and small-batch capacity (~{lead_time} business days).

How we keep it low-risk:
- We start with a mutual NCNDA before any drawing or BOM is shared.
- Within 24 hours, we return a side-by-side EU vs. Türkiye cost and lead-time benchmark.
- Zero obligation—if your current setup already beats ours, no hard feelings.

Would it make sense to keep us on file as a secondary option, or test us on one non-critical part this quarter?

Best regards,
İlkay Yıldız
Founder, Velrix AI
Gebze, Kocaeli, Türkiye
https://sourcing.velrix-ai.tech | info@velrix-ai.com"""
    return company_clean, subject, body


def run_matcher():
    if not os.path.exists(LEADS_FILE) or not os.path.exists(SUPPLIERS_FILE):
        print("[HATA] leads_ready.csv veya suppliers.csv bulunamadı.")
        return

    prev_sent = load_previous_sent()

    with open(SUPPLIERS_FILE, "r", encoding="utf-8", newline="") as f:
        suppliers = list(csv.DictReader(f))
    with open(LEADS_FILE, "r", encoding="utf-8", newline="") as f:
        leads = list(csv.DictReader(f))

    matches = []
    skipped = 0
    for lead in leads:
        dom = (lead.get("domain") or "").strip().lower()
        status = (lead.get("status") or "").strip()
        email = (lead.get("email_found") or "").strip()
        if status not in ("READY_TO_SEND", "QUALIFIED_READY") or not email:
            continue
        if dom in EXTRA_BLOCK_DOMAINS:
            skipped += 1
            continue

        best_supplier, best_score, best_reasons = None, -1, []
        for s in suppliers:
            sc, rsn = score_match(lead, s)
            if sc > best_score:
                best_supplier, best_score, best_reasons = s, sc, rsn

        if not best_supplier or best_score < 40:
            continue

        clean_name, subj, body = build_personalized_email(lead, best_supplier)
        sent_info = prev_sent.get(email.lower(), {})

        matches.append({
            "matched_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "match_score": best_score,
            "buyer_company": clean_name,
            "buyer_domain": dom,
            "buyer_country": lead.get("country", ""),
            "buyer_email": email,
            "supplier_id": best_supplier.get("supplier_id", ""),
            "supplier_name": _supplier_name(best_supplier),
            "supplier_region": _supplier_region(best_supplier),
            "supplier_certs": _supplier_certifications(best_supplier),
            "supplier_lead_time_days": str(_supplier_lead_time_days(best_supplier)),
            "supplier_status": _supplier_capacity_status(best_supplier),
            "commission_rate_pct": _supplier_commission_pct(best_supplier),
            "match_reasons": " | ".join(best_reasons),
            "email_subject": subj,
            "email_body": body,
            "ncnda_status": "PENDING",
            "rfq_status": "NOT_SENT",
            "source_url": lead.get("source_url", ""),
            "send_status": sent_info.get("send_status", ""),
            "sent_at": sent_info.get("sent_at", ""),
            "followup_stage": sent_info.get("followup_stage", "0"),
            "last_followup_at": sent_info.get("last_followup_at", ""),
            "reply_status": sent_info.get("reply_status", ""),
        })

    matches.sort(key=lambda x: x["match_score"], reverse=True)
    fieldnames = [
        "matched_at", "match_score", "buyer_company", "buyer_domain", "buyer_country",
        "buyer_email", "supplier_id", "supplier_name", "supplier_region", "supplier_certs",
        "supplier_lead_time_days", "supplier_status", "commission_rate_pct", "match_reasons",
        "email_subject", "email_body", "ncnda_status", "rfq_status", "source_url",
        "send_status", "sent_at", "followup_stage", "last_followup_at", "reply_status",
    ]
    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(matches)

    print("=== VELRIX AI MATCHER V2 (KİŞİSELLEŞTİRİLMİŞ & GÜVEN VEREN) ===")
    print(f"Elenen rakip/gürültü domain : {skipped}")
    print(f"Güncellenen eşleşme sayısı  : {len(matches)} -> '{OUTPUT_FILE}'\n")
    for m in matches[:6]:
        st = f" [ZATEN GÖNDERİLDİ: {m['sent_at']}]" if m["send_status"] == "SENT" else ""
        print(f"  [{m['match_score']}/100] {m['buyer_company']} ({m['buyer_country']}) -> {m['email_subject']}{st}")


if __name__ == "__main__":
    run_matcher()
