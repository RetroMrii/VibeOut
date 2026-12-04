import json
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_URL = "https://api.tvmaze.com"

SAMPLE_PAGES = [0, 10, 20, 30, 40]

OUTPUT_DIR = Path(__file__).parent / "raw" / "tvmaze"

FIELDS = [
    "id",
    "name",
    "type",
    "language",
    "genres",
    "status",
    "runtime",
    "averageRuntime",
    "premiered",
    "ended",
    "rating.average",
    "network",
    "webChannel",
    "externals.imdb",
    "externals.thetvdb",
    "summary",
    "image",
    "updated",
]


def create_session():
    session = requests.Session()

    session.headers.update({"User-Agent": "VibeOut-POC/0.1"})

    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
    )

    session.mount("https://", HTTPAdapter(max_retries=retry))

    return session


def fetch_page(session, page):
    response = session.get(
        f"{BASE_URL}/shows",
        params={"page": page},
        timeout=30,
    )

    response.raise_for_status()

    records = response.json()

    if not isinstance(records, list):
        raise ValueError("Expected a list of shows")

    return records


def get_nested_value(record, field):
    value = record

    for key in field.split("."):
        if not isinstance(value, dict):
            return None

        value = value.get(key)

    return value


def is_present(value):
    if value is None:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    if isinstance(value, (list, dict)):
        return bool(value)

    return True


def analyze_coverage(records):
    total = len(records)

    print("\nMETADATA COVERAGE")
    print("-" * 65)

    print(f"{'Field':25} {'Present':>10} {'Missing':>10} {'Coverage':>12}")

    for field in FIELDS:
        present = sum(is_present(get_nested_value(record, field)) for record in records)

        missing = total - present
        coverage = present / total * 100 if total else 0

        print(f"{field:25} {present:10} {missing:10} {coverage:11.2f}%")


def analyze_distribution(records):
    print("\nCONTENT TYPES")
    print("-" * 40)

    types = Counter(record.get("type") or "Missing" for record in records)

    for value, count in types.most_common():
        print(f"{value:25} {count:5}")

    print("\nTOP 10 LANGUAGES")
    print("-" * 40)

    languages = Counter(record.get("language") or "Missing" for record in records)

    for value, count in languages.most_common(10):
        print(f"{value:25} {count:5}")

    print("\nGENRES")
    print("-" * 40)

    genres = Counter(genre for record in records for genre in record.get("genres", []))

    for value, count in genres.most_common():
        print(f"{value:25} {count:5}")


def save_sample(records):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc)

    filename = f"sample_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"

    output_path = OUTPUT_DIR / filename

    payload = {
        "source": "TVmaze",
        "source_url": "https://www.tvmaze.com",
        "license": "CC BY-SA",
        "retrieved_at": timestamp.isoformat(),
        "sample_pages": SAMPLE_PAGES,
        "record_count": len(records),
        "records": records,
    }

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            payload,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print(f"\nSample saved to: {output_path}")


def main():
    records = []

    with create_session() as session:
        for page in SAMPLE_PAGES:
            print(f"Fetching page {page}...")

            page_records = fetch_page(session, page)
            records.extend(page_records)

            print(f"Retrieved {len(page_records)} records")

            time.sleep(1)

    if not records:
        raise RuntimeError("No records collected")

    unique_ids = {record["id"] for record in records}

    print("\nSAMPLE SUMMARY")
    print("-" * 40)
    print(f"Total records: {len(records)}")
    print(f"Unique IDs: {len(unique_ids)}")
    print(f"Duplicate IDs: {len(records) - len(unique_ids)}")

    save_sample(records)
    analyze_coverage(records)
    analyze_distribution(records)


if __name__ == "__main__":
    main()
