import argparse
import csv
import shutil
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CANDIDATES_PATH = BASE_DIR / "candidates_review.csv"
LEADS_PATH = BASE_DIR / "leads_ready.csv"
SUPPRESSION_PATH = BASE_DIR / "suppression_list.txt"
EVIDENCE_DIR = BASE_DIR / "evidence_exports"

APPROVED_VALUES = {"1", "true", "yes", "y", "approved", "onay", "evet"}


def load_suppression(path: Path) -> set[str]:
    if not path.exists():
        return set()
    items = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        cleaned = line.strip().lower()
        if cleaned and not cleaned.startswith("#"):
            items.add(cleaned)
    return items


def extract_domain(email: str, website: str = "") -> str:
    email = (email or "").strip().lower()
    if "@" in email:
        return email.split("@", 1)[1]
    domain = (website or "").strip().lower()
    domain = domain.replace("https://", "").replace("http://", "").split("/", 1)[0]
    return domain.removeprefix("www.")


def is_suppressed(email: str, website: str, suppressed: set[str]) -> bool:
    domain = extract_domain(email, website)
    email_l = (email or "").strip().lower()
    return (email_l and email_l in suppressed) or (domain and domain in suppressed)


def backup_leads(leads_path: Path, evidence_dir: Path) -> Path | None:
    if not leads_path.exists():
        return None
    evidence_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = evidence_dir / f"leads_ready_backup_{ts}.csv"
    shutil.copy2(leads_path, backup_path)
    return backup_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--confidence",
        nargs="*",
        default=[],
        help="Onay sutunu yoksa aktarilacak confidence degerleri (orn. HIGH MEDIUM)",
    )
    parser.add_argument(
        "--include-low-verify",
        action="store_true",
        help="LOW_VERIFY_REQUIRED satirlarin da aktarimina izin ver",
    )
    args = parser.parse_args()

    if not CANDIDATES_PATH.exists():
        raise FileNotFoundError(f"Eksik dosya: {CANDIDATES_PATH}")

    allowed_conf = {c.strip().upper() for c in args.confidence if c.strip()}
    suppressed = load_suppression(SUPPRESSION_PATH)

    existing_rows: list[dict[str, str]] = []
    fieldnames: list[str] = []
    seen_emails: set[str] = set()
    seen_domains: set[str] = set()

    if LEADS_PATH.exists():
        with LEADS_PATH.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames or [])
            for row in reader:
                norm = {k.strip(): (v or "").strip() for k, v in row.items() if k}
                existing_rows.append(norm)
                em = norm.get("email", "").lower()
                dom = extract_domain(em, norm.get("website", "") or norm.get("domain", ""))
                if em:
                    seen_emails.add(em)
                if dom:
                    seen_domains.add(dom)

    added = 0
    skipped_unapproved = 0
    skipped_confidence = 0
    skipped_suppressed = 0
    skipped_duplicate = 0
    candidate_fieldnames: list[str] = []

    with CANDIDATES_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        candidate_fieldnames = list(reader.fieldnames or [])
        has_review_col = any(
            c in {"review_status", "approved", "status"} for c in candidate_fieldnames
        )

        for row in reader:
            norm = {k.strip(): (v or "").strip() for k, v in row.items() if k}
            confidence = norm.get("confidence", "").upper()

            if has_review_col:
                status_val = (
                    norm.get("review_status")
                    or norm.get("approved")
                    or norm.get("status")
                    or ""
                ).lower()
                if status_val not in APPROVED_VALUES:
                    skipped_unapproved += 1
                    continue
            else:
                if not allowed_conf:
                    skipped_unapproved += 1
                    continue
                if confidence not in allowed_conf:
                    skipped_confidence += 1
                    continue

            if confidence == "LOW_VERIFY_REQUIRED" and not args.include_low_verify:
                skipped_confidence += 1
                continue

            email = (norm.get("candidate_email") or norm.get("email") or "").lower()
            domain = extract_domain(email, norm.get("domain") or norm.get("website") or "")
            website = norm.get("website") or (f"https://{domain}" if domain else "")

            if is_suppressed(email, website, suppressed):
                skipped_suppressed += 1
                continue

            if (email and email in seen_emails) or (domain and domain in seen_domains):
                skipped_duplicate += 1
                continue

            new_row = {
                "company": norm.get("company", ""),
                "contact_name": norm.get("contact_name", ""),
                "email": email,
                "website": website,
                "domain": domain,
                "segment": norm.get("segment", ""),
                "status": "READY_TO_SEND",
                "source": "candidates_review.csv",
                "match_type": norm.get("match_type", ""),
                "confidence": confidence,
                "added_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            for col in fieldnames:
                if col not in new_row:
                    new_row[col] = norm.get(col, "")

            existing_rows.append(new_row)
            if email:
                seen_emails.add(email)
            if domain:
                seen_domains.add(domain)
            added += 1

    if not fieldnames:
        base_cols = [
            "company",
            "contact_name",
            "email",
            "website",
            "domain",
            "segment",
            "status",
            "source",
            "match_type",
            "confidence",
            "added_at",
        ]
        extra_cols = [c for c in candidate_fieldnames if c not in base_cols]
        fieldnames = base_cols + extra_cols

    backup_path = backup_leads(LEADS_PATH, EVIDENCE_DIR)

    with LEADS_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in existing_rows:
            writer.writerow({col: row.get(col, "") for col in fieldnames})

    print(f"BACKUP={backup_path.name if backup_path else 'NONE'}")
    print(f"ADDED={added}")
    print(f"SKIPPED_UNAPPROVED={skipped_unapproved}")
    print(f"SKIPPED_CONFIDENCE={skipped_confidence}")
    print(f"SKIPPED_SUPPRESSED={skipped_suppressed}")
    print(f"SKIPPED_DUPLICATE={skipped_duplicate}")
    print(f"TOTAL_LEADS_READY={len(existing_rows)}")


if __name__ == "__main__":
    main()