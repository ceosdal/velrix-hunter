import csv
import email
import imaplib
import os
import re
from email.header import decode_header

MATCHES_FILE = "matches_ready.csv"
SUPPRESSION_FILE = "suppression_list.txt"
IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993

OPT_OUT_WORDS = ("unsubscribe", "remove me", "opt out", "opt-out", "stop emailing", "not interested", "no thanks", "do not contact")
HOT_RFQ_WORDS = ("drawing", "step file", "bom", "rfq", "quote", "pricing", "price", "lead time", "ncnda", "nda", "capacity", "part number", "specification")
BOUNCE_SENDERS = ("mailer-daemon", "postmaster", "delivery subsystem")


def decode_str(val):
    if not val:
        return ""
    out = []
    for text, enc in decode_header(val):
        if isinstance(text, bytes):
            out.append(text.decode(enc or "utf-8", errors="ignore"))
        else:
            out.append(str(text))
    return " ".join(out)


def extract_email_addr(raw):
    m = re.search(r"[\w\.\-\+]+@[\w\.\-]+\.\w+", raw or "")
    return m.group(0).lower() if m else ""


def get_body(msg):
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition", "")):
                try:
                    return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="ignore")
                except Exception:
                    return ""
    else:
        try:
            return msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8", errors="ignore")
        except Exception:
            return ""
    return ""


def add_to_suppression(addr):
    existing = set()
    if os.path.exists(SUPPRESSION_FILE):
        with open(SUPPRESSION_FILE, "r", encoding="utf-8") as f:
            existing = {line.strip().lower() for line in f if line.strip()}
    if addr and addr not in existing:
        with open(SUPPRESSION_FILE, "a", encoding="utf-8") as f:
            f.write(addr + "\n")


def run_watcher():
    user = os.environ.get("VELRIX_SMTP_USER", "")
    pwd = os.environ.get("VELRIX_SMTP_PASS", "")
    if not user or not pwd:
        print("[UYARI] VELRIX_SMTP_USER / VELRIX_SMTP_PASS tanimli degil.")
        return
    if not os.path.exists(MATCHES_FILE):
        return

    with open(MATCHES_FILE, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
        fieldnames = list(rows[0].keys()) if rows else []

    by_email = {r.get("buyer_email", "").strip().lower(): r for r in rows if r.get("buyer_email")}
    by_domain = {r.get("buyer_domain", "").strip().lower(): r for r in rows if r.get("buyer_domain")}
    updates = {"RFQ_HOT": 0, "REPLIED": 0, "OPT_OUT": 0, "BOUNCED": 0}

    try:
        mail = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
        mail.login(user, pwd)
        mail.select("INBOX")
        status, data = mail.search(None, "ALL")
        msg_ids = data[0].split()[-50:] if status == "OK" and data[0] else []

        for mid in msg_ids:
            res, msg_data = mail.fetch(mid, "(RFC822)")
            if res != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            sender = extract_email_addr(decode_str(msg.get("From", "")))
            subject = decode_str(msg.get("Subject", "")).lower()
            full_text = f"{subject} {get_body(msg).lower()}"

            if any(b in sender for b in BOUNCE_SENDERS) or "delivery status notification" in subject:
                for em, row in by_email.items():
                    if em in full_text and row.get("reply_status") != "BOUNCED":
                        row["reply_status"] = "BOUNCED"
                        add_to_suppression(em)
                        updates["BOUNCED"] += 1
                continue

            target = by_email.get(sender) or (by_domain.get(sender.split("@", 1)[1]) if "@" in sender else None)
            if not target or (target.get("reply_status") or "").upper() in ("OPT_OUT", "BOUNCED"):
                continue

            if any(w in full_text for w in OPT_OUT_WORDS):
                target["reply_status"] = "OPT_OUT"
                add_to_suppression(target.get("buyer_email", "").strip().lower())
                updates["OPT_OUT"] += 1
            elif any(w in full_text for w in HOT_RFQ_WORDS):
                if target.get("reply_status") != "RFQ_HOT":
                    target["reply_status"] = "RFQ_HOT"
                    updates["RFQ_HOT"] += 1
                    print(f"  [SICAK FIRSAT] {sender} ({target.get('buyer_company')})")
            elif target.get("reply_status") != "REPLIED":
                target["reply_status"] = "REPLIED"
                updates["REPLIED"] += 1
        mail.logout()
    except Exception as e:
        print(f"[IMAP HATA] {e}")
        return

    if sum(updates.values()) > 0:
        with open(MATCHES_FILE, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    print(f"IMAP OZET -> RFQ_HOT: {updates['RFQ_HOT']} | REPLIED: {updates['REPLIED']} | OPT_OUT: {updates['OPT_OUT']} | BOUNCED: {updates['BOUNCED']}")


if __name__ == "__main__":
    run_watcher()
