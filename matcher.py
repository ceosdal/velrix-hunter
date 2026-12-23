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
    if (supplier.get("capacity_status") or "").upper() != "OPEN":
        return 0, ["Kapasite kapalı"]

    lead_text = f"{lead.get('signal_title', '')} {lead.get('company', '')} {lead.get('domain', '')}"
    lead_tokens = tokenize(lead_text)
    cap_tokens = tokenize(supplier.get("capabilities", ""))

    overlap = sorted(lead_tokens.intersection(cap_tokens))
    if overlap:
        score += min(len(overlap) * 20, 50)
        reasons.append(f"Teknik eşleşme: {', '.join(overlap)}")
    else:
        score += 15
        reasons.append("Genel sanayi uyumu")

    certs = (supplier.get("certifications") or "").upper()
    if "ISO 9001" in certs:
        score += 20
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

    try:
        lt = int(supplier.get("lead_time_days", "30"))
        if lt <= 14:
            score += 10
            reasons.append(f"Hızlı teslim ({lt} gün)")
    except ValueError:
        pass

    return min(score, 100), reasons


def build_personalized_email(lead, supplier):
    domain = (lead.get("domain") or "").strip().lower()
    country = (lead.get("country") or "Europe").strip()
    company_clean, focus_area = clean_company_name(lead.get("company", ""), domain)

    certs = supplier.get("certifications", "ISO 9001")
    lead_time = supplier.get("lead_time_days", "10")
    city = supplier.get("city", "Gebze, Kocaeli")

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

We operate Velrix AI out of {city}, Türkiye's main industrial manufacturing hub, where we match European engineering teams with pre-vetted, {certs} certified shops that have open prototype and small-batch capacity (~{lead_time} business days).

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
            "supplier_name": best_supplier.get("company_name", ""),
            "supplier_certs": best_supplier.get("certifications", ""),
            "commission_rate_pct": best_supplier.get("commission_rate_pct", ""),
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
        "buyer_email", "supplier_id", "supplier_name", "supplier_certs",
        "commission_rate_pct", "match_reasons", "email_subject", "email_body",
        "ncnda_status", "rfq_status", "source_url", "send_status", "sent_at",
        "followup_stage", "last_followup_at", "reply_status",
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
