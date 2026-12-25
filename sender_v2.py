import csv
import os
import smtplib
import ssl
import time
from datetime import datetime
from email.message import EmailMessage

MATCHES_FILE = "matches_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"

# Güvenlik Kilitleri
DRY_RUN = False  # Gerçek gönderim için False yap
MIN_SCORE = 60  # Sadece 60+ puanlı eşleşmelere gönder
MAX_PER_RUN = 2  # İlk pilot için 1
DELAY_SECONDS = 8  # Mailler arası bekleme

SMTP_HOST = os.environ.get("VELRIX_SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("VELRIX_SMTP_PORT", "587"))
SMTP_USER = os.environ.get("VELRIX_SMTP_USER", "")
SMTP_PASS = os.environ.get("VELRIX_SMTP_PASS", "")
REPLY_TO = os.environ.get("VELRIX_REPLY_TO", "info@velrix-ai.com")


def load_suppression():
    if not os.path.exists(SUPPRESSION_FILE):
        return set()
    with open(SUPPRESSION_FILE, "r", encoding="utf-8") as f:
        return {line.strip().lower() for line in f if line.strip()}


def connect_smtp():
    ctx = ssl.create_default_context()
    if SMTP_PORT == 465:
        conn = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=20, context=ctx)
    else:
        conn = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20)
        conn.ehlo()
        conn.starttls(context=ctx)
        conn.ehlo()
    conn.login(SMTP_USER, SMTP_PASS)
    return conn


def run_sender():
    if not os.path.exists(MATCHES_FILE):
        print(f"[HATA] '{MATCHES_FILE}' bulunamadı. Önce python matcher.py çalıştır.")
        return

    suppression = load_suppression()
    with open(MATCHES_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
        fieldnames = list(rows[0].keys()) if rows else []

    for extra in ("send_status", "sent_at"):
        if extra not in fieldnames:
            fieldnames.append(extra)

    candidates = []
    for r in rows:
        email = (r.get("buyer_email") or "").strip().lower()
        status = (r.get("send_status") or "").strip().upper()
        try:
            score = int(r.get("match_score", 0))
        except ValueError:
            score = 0

        if not email or status == "SENT" or email in suppression:
            continue
        if score >= MIN_SCORE:
            candidates.append(r)

    print(f"=== VELRIX AI SENDER V2 (DRY_RUN={DRY_RUN}) ===")
    print(f"Eşik (MIN_SCORE>={MIN_SCORE}) geçen aday : {len(candidates)}")
    print(f"Bu çalıştırmada işlenecek (MAX_PER_RUN) : {min(len(candidates), MAX_PER_RUN)}\n")

    if not candidates:
        print("Gönderime uygun yeni eşleşme yok.")
        return

    to_send = candidates[:MAX_PER_RUN]

    if DRY_RUN:
        for r in to_send:
            print(f"[DRY_RUN] KİME: {r['buyer_email']} | FİRMA: {r['buyer_company']} | SKOR: {r['match_score']}/100")
            print(f"          KONU: {r['email_subject']}")
            print(f"          EŞLEŞEN: {r['supplier_name']} (Komisyon: %{r['commission_rate_pct']})\n")
        print("Simülasyon tamamlandı. Gerçek gönderim için SMTP bilgilerini girip DRY_RUN = False yap.")
        return

    if not SMTP_USER or not SMTP_PASS:
        print("[HATA] VELRIX_SMTP_USER veya VELRIX_SMTP_PASS tanımlı değil.")
        return

    sent_count = 0
    try:
        with connect_smtp() as smtp:
            for idx, r in enumerate(to_send):
                recipient = (r.get("buyer_email") or "").strip()
                if not recipient:
                    continue

                msg = EmailMessage()
                msg["From"] = f"İlkay Yıldız | Velrix AI <{SMTP_USER}>"
                msg["To"] = recipient
                msg["Reply-To"] = REPLY_TO
                msg["Subject"] = r["email_subject"]
                msg.set_content(r["email_body"])

                smtp.send_message(msg)
                r["send_status"] = "SENT"
                r["sent_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                sent_count += 1
                print(f"[SENT] {recipient} ({r['buyer_company']}) - Skor: {r['match_score']}")

                if idx < len(to_send) - 1:
                    time.sleep(DELAY_SECONDS)
    except (OSError, smtplib.SMTPException) as exc:
        print(f"[HATA] SMTP gönderim yapılamadı: {exc}")
        return

    with open(MATCHES_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nToplam gönderilen: {sent_count} -> '{MATCHES_FILE}' güncellendi.")


if __name__ == "__main__":
    run_sender()
