import csv
import hashlib
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

MEMORY_FILE = "intel_memory.json"
INTEL_OUT = "intel_signals.csv"

QUERIES = [
    '("precision CNC" OR "CNC machining") ("expansion" OR "new facility" OR "capacity") (UK OR Germany OR Sweden OR France)',
    '("contract manufacturing" OR "machined components") ("supply chain" OR "lead time" OR "nearshoring") Europe',
    '("ISO 9001" OR "AS9100") ("investment" OR "production line" OR "overflow") manufacturing Europe',
    '("industrial automation" OR "robotics" OR "defense") ("subcontract" OR "supplier" OR "sourcing") Europe',
]


def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()


def save_memory(mem):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(mem)), f, ensure_ascii=False, indent=2)


def fetch_rss(query):
    encoded = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=en-GB&gl=GB&ceid=GB:en"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    items = []
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item")[:10]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            pub_date = (item.findtext("pubDate") or "").strip()
            source = (item.findtext("source") or "").strip()
            if title and link:
                items.append({
                    "title": title,
                    "link": link,
                    "pub_date": pub_date,
                    "source": source,
                })
    except Exception as e:
        print(f"[RSS UYARI] {e}")
    return items


def run_intel():
    mem = load_memory()
    new_rows = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    for q in QUERIES:
        for it in fetch_rss(q):
            sig_id = hashlib.md5(it["link"].encode("utf-8")).hexdigest()[:12]
            if sig_id in mem:
                continue
            mem.add(sig_id)
            new_rows.append({
                "found_at": now,
                "signal_id": sig_id,
                "source": it["source"],
                "pub_date": it["pub_date"],
                "title": it["title"],
                "link": it["link"],
            })

    save_memory(mem)
    file_exists = os.path.exists(INTEL_OUT)
    if new_rows:
        with open(INTEL_OUT, "a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["found_at", "signal_id", "source", "pub_date", "title", "link"])
            if not file_exists:
                writer.writeheader()
            writer.writerows(new_rows)

    print(f"Yeni yakalanan canli sinyal : {len(new_rows)} (Toplam hafiza: {len(mem)})")
    for r in new_rows[:5]:
        print(f"  + [{r['source']}] {r['title'][:90]}")


if __name__ == "__main__":
    run_intel()
