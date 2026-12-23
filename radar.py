import csv
import os
import time
from datetime import datetime
from ddgs import DDGS

OUTPUT_FILE = "signals_found.csv"

QUERIES = [
    ("Germany", "Job Posting", "Strategic Buyer CNC Germany"),
    ("Germany", "Job Posting", "Supplier Quality Engineer CNC Germany"),
    ("Germany", "Sourcing Need", "CNC machining subcontracting Germany ISO 9001"),
    ("Netherlands", "Job Posting", "Procurement Manager PCB Netherlands"),
    ("Netherlands", "Sourcing Need", "SMT PCB assembly supplier Netherlands"),
    ("UK", "Sourcing Need", "CNC machining supplier ISO 9001 UK"),
    ("UK", "Job Posting", "Supply Chain Buyer precision engineering UK"),
    ("Sweden", "Sourcing Need", "CNC machining contract manufacturing Sweden"),
    ("France", "Sourcing Need", "usinage CNC sous-traitance ISO 9001 France"),
    ("Europe", "Expansion", "CNC manufacturing facility expanding Germany"),
]


def load_existing_urls(path):
    if not os.path.exists(path):
        return set()
    with open(path, "r", encoding="utf-8", newline="") as f:
        return {
            (r.get("source_url") or "").strip()
            for r in csv.DictReader(f)
            if (r.get("source_url") or "").strip()
        }


def run_radar():
    seen_urls = load_existing_urls(OUTPUT_FILE)
    file_exists = os.path.exists(OUTPUT_FILE)
    fieldnames = [
        "date_found",
        "country",
        "signal_type",
        "query",
        "title",
        "snippet",
        "source_url",
        "status",
    ]

    added = 0
    with DDGS() as ddgs, open(OUTPUT_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()

        for country, signal_type, query in QUERIES:
            print(f"[TARANIYOR] {country} | {signal_type} -> {query}")
            try:
                hits = list(ddgs.text(query, max_results=6))
            except Exception as e:
                print(f"  [HATA] {e}")
                hits = []

            new_in_query = 0
            for hit in hits:
                link = (hit.get("href") or "").strip()
                if not link or link in seen_urls:
                    continue
                seen_urls.add(link)
                title = (hit.get("title") or "").strip()
                snippet = (hit.get("body") or "").strip()
                writer.writerow(
                    {
                        "date_found": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "country": country,
                        "signal_type": signal_type,
                        "query": query,
                        "title": title,
                        "snippet": snippet,
                        "source_url": link,
                        "status": "NEW_SIGNAL",
                    }
                )
                added += 1
                new_in_query += 1
            print(f"  -> {new_in_query} yeni sinyal eklendi")
            time.sleep(1.5)

    print(f"\nTamamlandı! {added} yeni sinyal eklendi (toplam benzersiz URL: {len(seen_urls)}).")


if __name__ == "__main__":
    run_radar()
