import csv
import hashlib
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

SUPPLIER_MEMORY = "tr_supplier_memory.json"
SUPPLIER_LEADS = "tr_suppliers_discovered.csv"

TR_QUERIES = [
    '"talaşlı imalat" (Kocaeli OR Gebze OR İstanbul OR Tuzla OR ihracat)',
    '"CNC işleme" OR "otomat" (Kocaeli OR Gebze OR İMES OR GOSB OR TOSB)',
    '"havacılık" OR "savunma sanayi" ("AS9100" OR "ISO 9001") (Kocaeli OR İstanbul)',
    '("precision machining" OR "CNC") Turkey export manufacturing',
]


def load_mem():
    if os.path.exists(SUPPLIER_MEMORY):
        try:
            with open(SUPPLIER_MEMORY, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()


def save_mem(mem):
    with open(SUPPLIER_MEMORY, "w", encoding="utf-8") as f:
        json.dump(sorted(list(mem)), f, ensure_ascii=False, indent=2)


def fetch_rss(query):
    encoded = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded}&hl=tr&gl=TR&ceid=TR:tr"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    items = []
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item")[:15]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            source = (item.findtext("source") or "").strip()
            if title and link:
                items.append({"title": title, "link": link, "source": source})
    except Exception as e:
        print(f"[TR RSS UYARI] {e}")
    return items


def run_tr_hunter():
    mem = load_mem()
    new_rows = []
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    for q in TR_QUERIES:
        for it in fetch_rss(q):
            sig_id = hashlib.md5(it["link"].encode("utf-8")).hexdigest()[:12]
            if sig_id in mem:
                continue
            mem.add(sig_id)
            new_rows.append({
                "found_at": now,
                "signal_id": sig_id,
                "source": it["source"],
                "title": it["title"],
                "link": it["link"],
                "status": "NEW_TR_SUPPLIER_SIGNAL",
            })

    save_mem(mem)
    exists = os.path.exists(SUPPLIER_LEADS)
    if new_rows:
        with open(SUPPLIER_LEADS, "a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=["found_at", "signal_id", "source", "title", "link", "status"]
            )
            if not exists:
                writer.writeheader()
            writer.writerows(new_rows)

    print(f"=== TR URETICI AVCISI ({now}) ===")
    print(f"Yeni yakalanan TR uretici sinyali : {len(new_rows)} (Toplam hafiza: {len(mem)})")
    for r in new_rows[:10]:
        print(f"  + [{r['source']}] {r['title'][:90]}")


if __name__ == "__main__":
    run_tr_hunter()
