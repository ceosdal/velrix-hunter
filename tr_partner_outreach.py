import csv
import os
import smtplib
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


def build_tr_email(row):
    company = (row.get("company") or "Yetkili").strip()
    commission = (row.get("commission_pct") or "8").strip()
    subject = f"{company} — Avrupa Kaynaklı Hazır RFQ & İhracat Kapasite Ortaklığı"
    body = f"""Merhaba {company} Ekibi,

Ben İlkay Yıldız, Velrix AI kurucusuyum. Avrupa'daki (İngiltere, Almanya, İsveç vb.) hassas CNC, talaşlı imalat ve endüstriyel mühendislik firmalarının yedek üretim kapasitesi taleplerini doğrudan Kocaeli / İstanbul hattındaki güvenilir üreticilerle eşleştiriyoruz.

Çalışma modelimiz iki taraf için de risksizdir:
- Sıfır pazarlama/satış maliyetiyle hazır teknik çizim (STEP/PDF) ve RFQ akışı sağlıyoruz.
- Tüm süreç karşılıklı NCNDA (Gizlilik ve Aradan Çıkarmama Sözleşmesi) ile korunur.
- Sadece iş gerçekleşip faturalandırıldığında %{commission} başarı komisyonu uygulanır; iş olmazsa herhangi bir ücret yoktur.

Eğer önümüzdeki dönem için Avrupa ihracat kapasiteniz açıksa ve güncel makine parkuru / sertifika (ISO 9001, AS9100 vb.) bilginizi paylaşırsanız, elimizdeki aktif taleplerden uygun olanları öncelikli olarak size yönlendirelim.

İyi çalışmalar dilerim,
İlkay Yıldız
Velrix AI
info@velrix-ai.com
"""
    return subject, body


def send_mail(to_email, subject, body):
    msg = EmailMessage()
    msg["From"] = f"Velrix AI <{SMTP_USER}>"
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

    for col in ("partner_send_status", "partner_sent_at"):
        if col not in fieldnames:
            fieldnames.append(col)

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    sent_count = 0

    print(f"=== TR PARTNER OUTREACH (DRY_RUN={DRY_RUN}) ===")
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

        subject, body = build_tr_email(row)
        try:
            if not DRY_RUN:
                send_mail(email, subject, body)
            row["partner_send_status"] = "SENT"
            row["partner_sent_at"] = now
            sent_count += 1
            print(f"  [GONDERILDI] {row.get('company')} -> {email}")
        except Exception as e:
            print(f"  [HATA] {row.get('company')} ({email}): {e}")

    with open(SUPPLIERS_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Bu calistirmada TR ortaklik maili gonderilen: {sent_count}")


if __name__ == "__main__":
    run_tr_outreach()
