import csv
import os
import re
from datetime import datetime

INTEL_FILE = "intel_signals.csv"
CANDIDATES_FILE = "intel_candidates.csv"
LEADS_FILE = "leads_ready.csv"

# Haber başlıklarında sık geçen ama firma olmayan kelimeler
STOP_PREFIXES = (
    "how ", "why ", "what ", "new ", "market insight", "the ", "global ",
    "european ", "uk ", "us ", "report:", "analysis:", "inside ", "top ",
)

ACTION_SPLIT_RE = re.compile(
    r"\s+(?:announces|expands|acquires|launches|invests|opens|wins|secures|partners|unveils|plans|to\s+expand|’s\s+acquisitions|'s\s+acquisitions)\b",
    re.IGNORECASE,
)


def is_blocked(text):
    if not os.path.exists("blocked_keywords.txt"):
        return False
    low = (text or "").lower()
    with open("blocked_keywords.txt", "r", encoding="utf-8") as f:
        return any(line.strip().lower() in low for line in f if line.strip())


def extract_company(title):
    if is_blocked(title):
        return ""
    clean = re.split(r"\s+[-|]\s+", title or "")[0].strip()
    if not clean:
        return ""
    low = clean.lower()
    if low.startswith(STOP_PREFIXES) and "how " not in low:
        return ""
    if low.startswith("how "):
        clean = re.sub(r"^how\s+", "", clean, flags=re.IGNORECASE).strip()

    parts = ACTION_SPLIT_RE.split(clean)
    if len(parts) > 1:
        candidate = parts[0].strip()
        if 2 <= len(candidate) <= 55 and len(candidate.split()) <= 6:
            return candidate
    return ""


def load_existing_companies():
    existing = set()
    for path, col in ((CANDIDATES_FILE, "company"), (LEADS_FILE, "company")):
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    val = (r.get(col) or "").strip().lower()
                    if val:
                        existing.add(val)
    return existing


def run_bridge():
    if not os.path.exists(INTEL_FILE):
        print("[UYARI] intel_signals.csv bulunamadi.")
        return

    existing = load_existing_companies()
    new_candidates = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    with open(INTEL_FILE, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            title = row.get("title", "")
            comp = extract_company(title)
            if not comp:
                continue
            key = comp.lower()
            if key in existing:
                continue
            existing.add(key)
            new_candidates.append({
                "discovered_at": now,
                "company": comp,
                "signal_title": title,
                "source": row.get("source", ""),
                "link": row.get("link", ""),
                "status": "NEEDS_DOMAIN",
            })

    file_exists = os.path.exists(CANDIDATES_FILE)
    if new_candidates:
        with open(CANDIDATES_FILE, "a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["discovered_at", "company", "signal_title", "source", "link", "status"],
            )
            if not file_exists:
                writer.writeheader()
            writer.writerows(new_candidates)

    print(f"=== INTEL -> LEADS KOPRUSU ({now}) ===")
    print(f"Ayiklanan yeni sanayi firmasi : {len(new_candidates)} -> '{CANDIDATES_FILE}'")
    for c in new_candidates[:8]:
        print(f"  + {c['company']} | {c['source']}")


if __name__ == "__main__":
    run_bridge()

