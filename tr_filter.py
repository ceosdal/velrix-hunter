import csv
import os
import re
from datetime import datetime

IN_FILE = "tr_suppliers_discovered.csv"
OUT_FILE = "tr_suppliers_clean.csv"

NOISE_WORDS = (
    "vefat", "halı saha", "fifa", "büyükşehir", "belediye", "sempozyum",
    "köyü", "lojistik köy", "çınarı", "zeminler", "röportaj", "atölyesi",
    "saat gibi", "açıklandı mı", "toplantı", "aynı çatı", "geleceğine", "hastane", "tcdd", "faresi", "polis", "kiralarken", "konkordato", "otomat yeri", "otomatlara", "milyonlar isteniyor",
)

SIGNAL_WORDS = (
    "otomat", "hidrolik", "cnc", "talaşlı", "kalıp", "makina", "makine",
    "metal", "sac", "döküm", "savunma", "havacılık", "fabrika", "yatırım",
    "ihracat", "üretim", "sanayi", "mühendislik", "endüstri", "as9100", "iso 9001",
)


def extract_tr_name(title):
    clean = re.split(r"\s+[-|]\s+", title or "")[0].strip()
    m = re.search(
        r"([A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ0-9&\.\-\s]{2,35}?(?:Otomat|Hidrolik|Makina|Makine|Metal|Kalıp|CNC|Mühendislik|Sanayi|Savunma|Havacılık|Teknoloji|Endüstri))",
        clean,
    )
    if m:
        return m.group(1).strip()
    return clean[:55]


def run_filter():
    if not os.path.exists(IN_FILE):
        print(f"[UYARI] {IN_FILE} bulunamadi.")
        return

    kept = []
    seen = set()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    with open(IN_FILE, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            title = (row.get("title") or "").strip()
            low = title.lower()
            if any(nw in low for nw in NOISE_WORDS):
                continue
            if not any(sw in low for sw in SIGNAL_WORDS):
                continue
            key = low[:45]
            if key in seen:
                continue
            seen.add(key)
            kept.append({
                "filtered_at": now,
                "candidate_name": extract_tr_name(title),
                "source": row.get("source", ""),
                "title": title,
                "link": row.get("link", ""),
                "status": "READY_FOR_OUTREACH",
            })

    with open(OUT_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["filtered_at", "candidate_name", "source", "title", "link", "status"]
        )
        writer.writeheader()
        writer.writerows(kept)

    print(f"=== TR URETICI FILTRESI ({now}) ===")
    print(f"Gürültüden temizlenen gerçek aday : {len(kept)} -> '{OUT_FILE}'")
    for r in kept[:10]:
        print(f"  + {r['candidate_name']} | [{r['source']}]")


if __name__ == "__main__":
    run_filter()

