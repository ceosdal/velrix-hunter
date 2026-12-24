from __future__ import annotations

import csv
import os
import re
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

LEADS_FILE = Path("leads_ready.csv")
MATCHES_FILE = Path("matches_ready.csv")
OUTPUT_DIR = Path("outbox_demo_requests_eml")
QUEUE_FILE = Path("demo_request_queue.csv")
BRIEF_FILE = Path("demo_request_brief.txt")
SUPPRESSION_FILE = Path("suppression_list.txt")
MAX_TARGETS = 8
MIN_MATCH_SCORE = 55


DEMO_SUBJECTS = [
    "Velrix AI için anonim demo veri talebi",
    "Velrix AI pilot çalışması için örnek süreç verisi",
    "Üretim akışı doğrulaması için kısa veri talebi",
]


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _load_suppression() -> set[str]:
    if not SUPPRESSION_FILE.exists():
        return set()
    return {
        line.strip().lower()
        for line in SUPPRESSION_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _safe_name(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", _clean(text))[:60] or "target"


def _pick_best(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    scored: list[tuple[int, dict[str, str]]] = []
    for row in rows:
        try:
            score = int(_clean(row.get("match_score", "0")) or 0)
        except ValueError:
            score = 0
        if score >= MIN_MATCH_SCORE:
            scored.append((score, row))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [row for _, row in scored]


def _company_from_row(row: dict[str, str]) -> str:
    return _clean(
        row.get("buyer_company")
        or row.get("company")
        or row.get("company_name")
        or row.get("company_guess")
        or row.get("name")
    ) or "Target Company"


def _email_from_row(row: dict[str, str]) -> str:
    return _clean(
        row.get("buyer_email")
        or row.get("email_found")
        or row.get("email")
        or row.get("candidate_email")
    ).lower()


def _country_from_row(row: dict[str, str]) -> str:
    return _clean(row.get("buyer_country") or row.get("country") or "") or "Europe"


def _reason_from_row(row: dict[str, str]) -> str:
    return _clean(
        row.get("match_reasons")
        or row.get("signal_title")
        or row.get("signal_detail")
        or row.get("source_url")
    )


def _build_body(company: str, country: str, reason: str) -> str:
    return f"""Merhaba {company} ekibi,

Ben İlkay Yıldız. GOSB Teknopark bünyesinde geliştirdiğim Velrix AI üzerinde çalışıyorum. Üretim ve operasyon akışlarında kayıt, takip ve eşleştirme süreçlerini daha görünür ve ölçülebilir hale getiren bir sistem geliştiriyoruz.

Ürünü gerçek saha verisine göre daha doğru şekillendirebilmek için, mümkünse anonimleştirilmiş bir demo veri seti veya örnek süreç akışı paylaşabilir misiniz?

Özellikle aşağıdaki veriler bizim için çok faydalı olur:
- sipariş / talep kayıtları
- ürün / parça / iş emri yapısı
- teklif / RFQ akışları
- vardiya, bakım, kalite veya onay süreçleri
- raporlama veya takip ekranlarına ait örnek alanlar

Amacım ticari bir entegrasyon dayatmak değil; önce veri yapısını doğru anlayıp, size de gerçekten değer üretebilecek bir çözüm kurgulamak. Veri yalnızca anonimleştirilmiş veya demo formatında olsa dahi yeterlidir.

İlgili gördüğüm bağlam: {reason}
Bölge: {country}

Uygun görürseniz, size hangi tür verinin işimize yarayacağını tek sayfalık kısa bir özet halinde de iletebilirim. Dilerseniz telefon veya kısa bir çevrim içi görüşme ile de ilerleyebiliriz.

Teşekkür ederim,
İlkay Yıldız
Velrix AI
GOSB Teknopark
info@velrix-ai.com"""


def _build_subject(company: str, country: str) -> str:
    base = DEMO_SUBJECTS[0]
    if country in {"Germany", "Netherlands", "France", "Sweden", "UK"}:
        base = DEMO_SUBJECTS[1]
    return f"{base} — {company}"


def _rows_from_inputs() -> list[dict[str, str]]:
    leads = _read_csv(LEADS_FILE)
    matches = _read_csv(MATCHES_FILE)
    suppression = _load_suppression()

    rows: list[dict[str, str]] = []

    for row in matches:
        email = _email_from_row(row)
        if not email or email in suppression:
            continue
        rows.append(
            {
                "company": _company_from_row(row),
                "email": email,
                "country": _country_from_row(row),
                "reason": _reason_from_row(row),
                "source": "match",
                "score": _clean(row.get("match_score", "")),
            }
        )

    for row in leads:
        status = _clean(row.get("status", "")).upper()
        if status not in {"READY_TO_SEND", "QUALIFIED_READY"}:
            continue
        email = _email_from_row(row)
        if not email or email in suppression:
            continue
        rows.append(
            {
                "company": _company_from_row(row),
                "email": email,
                "country": _country_from_row(row),
                "reason": _reason_from_row(row),
                "source": "lead",
                "score": _clean(row.get("match_score", "")),
            }
        )

    seen: set[str] = set()
    unique_rows: list[dict[str, str]] = []
    for row in rows:
        key = row["email"]
        if key in seen:
            continue
        seen.add(key)
        unique_rows.append(row)

    unique_rows.sort(key=lambda r: (r["source"] != "match", r["company"].lower()))
    return unique_rows[:MAX_TARGETS]


def main() -> None:
    if not LEADS_FILE.exists() and not MATCHES_FILE.exists():
        print("[HATA] lead veya match dosyası bulunamadı.")
        return

    targets = _rows_from_inputs()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    queue_fields = ["created_at", "company", "email", "country", "reason", "source", "subject", "eml_path"]
    written: list[dict[str, str]] = []
    brief_lines = [
        f"=== VELRIX DEMO DATA REQUESTS ({datetime.now().strftime('%Y-%m-%d %H:%M')}) ===",
        f"Hedeflenen kayıt sayısı: {len(targets)}",
        "",
    ]

    for idx, row in enumerate(targets, start=1):
        company = row["company"]
        email = row["email"]
        country = row["country"]
        reason = row["reason"]
        subject = _build_subject(company, country)
        body = _build_body(company, country, reason)

        msg = EmailMessage()
        msg["From"] = "İlkay Yıldız <info@velrix-ai.com>"
        msg["To"] = email
        msg["Reply-To"] = "info@velrix-ai.com"
        msg["Subject"] = subject
        msg.set_content(body)

        eml_name = f"demo_request_{idx:02d}_{_safe_name(company)}_{_safe_name(email)}.eml"
        eml_path = OUTPUT_DIR / eml_name
        eml_path.write_bytes(bytes(msg))

        written.append(
            {
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "company": company,
                "email": email,
                "country": country,
                "reason": reason,
                "source": row["source"],
                "subject": subject,
                "eml_path": str(eml_path),
            }
        )

        brief_lines.append(f"- {company} | {country} | {email} | {row['source']} | {subject}")

    with QUEUE_FILE.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=queue_fields)
        writer.writeheader()
        writer.writerows(written)

    BRIEF_FILE.write_text("\n".join(brief_lines) + "\n", encoding="utf-8")

    print("=== VELRIX DEMO DATA REQUESTS ===")
    print(f"Hazırlanan taslak sayısı: {len(written)} -> '{OUTPUT_DIR}'")
    print(f"Kuyruk dosyası: '{QUEUE_FILE}'")
    if written:
        print("İlk hedef:")
        first = written[0]
        print(f"  {first['company']} | {first['email']} | {first['subject']}")


if __name__ == "__main__":
    main()
