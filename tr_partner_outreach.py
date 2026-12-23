import csv
import os
import re
import smtplib
import urllib.request
from datetime import datetime
from email.message import EmailMessage

SUPPLIERS_FILE = "suppliers.csv"
DRY_RUN = False
MAX_TR_PER_RUN = 2

SMTP_HOST = os.getenv("VELRIX_SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("VELRIX_SMTP_PORT", "587"))
SMTP_USER = os.getenv("VELRIX_SMTP_USER", "")
SMTP_PASS = os.getenv("VELRIX_SMTP_PASS", "")
REPLY_TO = os.getenv("VELRIX_REPLY_TO", SMTP_USER or "info@velrix-ai.com")

CAPABILITY_KEYWORDS = {
    "hidrolik": "hidrolik sistem ve bileşen imalatı",
    "pnömatik": "pnömatik sistemler",
    "cnc": "hassas CNC talaşlı imalat",
    "torna": "CNC torna ve silindirik parça işleme",
    "freze": "CNC frezeleme",
    "otomat": "otomat ve seri parça üretimi",
    "sac": "sac metal ve şekillendirme",
    "kaynak": "endüstriyel kaynaklı imalat",
    "kalıp": "kalıp tasarımı ve imalatı",
    "savunma": "savunma sanayii standartlarında üretim",
    "havacılık": "havacılık sektörü hassas imalatı",
    "otomotiv": "otomotiv yan sanayi seri üretimi",
    "valf": "valf ve akış kontrol bileşenleri",
    "silindir": "hidrolik/pnömatik silindir imalatı",
    "dişli": "dişli ve güç aktarım elemanları",
    "döküm": "döküm ve son işleme",
    "enjeksi": "plastik/metal enjeksiyon",
}


def analyze_supplier_site(domain):
    if not domain:
        return []
    url = f"https://www.{domain}" if not domain.startswith("http") else domain
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    html = ""
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read().decode("utf-8", errors="ignore").lower()
    except Exception:
        try:
            with urllib.request.urlopen(url.replace("www.", ""), timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore").lower()
        except Exception:
            return []

    text = re.sub(r"<[^>]+>", " ", html)
    detected = []
    for kw, label in CAPABILITY_KEYWORDS.items():
        if kw in text and label not in detected:
            detected.append(label)
        if len(detected) >= 3:
            break
    return detected


def build_tr_email(row):
    company = (row.get("company") or "Yetkili").strip()
    domain = (row.get("domain") or "").strip()
    commission = (row.get("commission_pct") or "8").strip()

    caps = analyze_supplier_site(domain)
    if caps:
        cap_str = ", ".join(caps)
        intro_line = (
            f"{company} bünyesindeki {cap_str} odağınızı inceledik. "
            "Avrupa'daki endüstriyel alıcılarımızın benzer kabiliyetlerdeki "
            "yedek üretim kapasitesi talepleriyle doğrudan örtüştüğünü düşünüyoruz."
        )
        subject = f"{company} — Avrupa İhracat & {caps[0].capitalize()} Kapasite Ortaklığı"
    else:
        intro_line = (
            f"{company}'in Kocaeli/İstanbul sanayi bölgesindeki üretim altyapısını inceledik. "
            "Avrupa'daki mühendislik ve makine üreticilerinin dış kaynak (subcontracting) "
            "taleplerini doğrudan güvenilir Türk üreticilerle eşleştiriyoruz."
        )
        subject = f"{company} — Avrupa Kaynaklı Hazır RFQ & İhracat Kapasite Ortaklığı"

    body = f"""Merhaba {company} Ekibi,

Ben İlkay Yıldız, Velrix AI kurucusuyum. {intro_line}

Çalışma modelimiz her iki taraf için de tamamen risksiz ve şeffaftır:
• Sıfır satış/pazarlama maliyetiyle hazır teknik resim (STEP/PDF) ve RFQ akışı sağlıyoruz.
• Tüm teknik dokümanlar ve firma kimlikleri karşılıklı NCNDA (Gizlilik ve Aradan Çıkarmama Sözleşmesi) ile korunur.
• Herhangi bir ön ücret veya abonelik yoktur; yalnızca teklifiniz onaylanıp faturalandırıldığında %{commission} başarı komisyonu uygulanır.

Önümüzdeki çeyrek için Avrupa ihracat kapasiteniz uygunsa; güncel sertifikalarınız (ISO 9001 vb.), öncelikli makine parkurunuz ve ortalama termin sürenizle kısaca dönüş yapabilirsiniz. Kriterlerinize uyan ilk aktif talebi doğrudan önceliklendirelim.

İyi çalışmalar dilerim,

İlkay Yıldız
Kurucu | Velrix AI
Gebze / Kocaeli, Türkiye
info@velrix-ai.com
"""
    return subject, body, caps


def send_mail(to_email, subject, body):
    msg = EmailMessage()
    msg["From"] = f"İlkay Yıldız | Velrix AI <{SMTP_USER}>"
    msg["To"] = to_email
    msg["Reply-To"] = REPLY_TO
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)


def run_tr_outreach():
    if not os.path.exists(SUPPLIERS_FILE):
        print(f"[UYARI] {SUPPLIERS_FILE} bulunamadi.")
        return

    with open(SUPPLIERS_FILE, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    for col in ("partner_send_status", "partner_sent_at", "detected_capabilities"):
        if col not in fieldnames:
            fieldnames.append(col)

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    sent_count = 0

    print(f"=== TR PARTNER OUTREACH - KISISELLESTIRILMIS (DRY_RUN={DRY_RUN}) ===")
    if not DRY_RUN and (not SMTP_USER or not SMTP_PASS):
        print("[BILGI] SMTP ortami ayarlanmadigi icin gonderim atlandi.")
        return

    for row in rows:
        if sent_count >= MAX_TR_PER_RUN:
            break
        if row.get("partner_send_status") == "SENT":
            continue
        email = (row.get("email") or "").strip()
        if not email or "@" not in email:
            continue

        subject, body, caps = build_tr_email(row)
        row["detected_capabilities"] = ", ".join(caps) if caps else "GENEL_IMALAT"
        try:
            if not DRY_RUN:
                send_mail(email, subject, body)
            row["partner_send_status"] = "SENT"
            row["partner_sent_at"] = now
            sent_count += 1
            print(f"  [GONDERILDI] {row.get('company')} -> {email} | Kabiliyet: {row['detected_capabilities']}")
        except Exception as e:
            print(f"  [HATA] {row.get('company')} ({email}): {e}")

    with open(SUPPLIERS_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Bu calistirmada kisisellestirilmis TR ortaklik maili gonderilen: {sent_count}")


if __name__ == "__main__":
    run_tr_outreach()
