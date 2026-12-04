import gzip
import json
from collections import Counter
from datetime import datetime, timezone, timedelta
from statistics import median

import requests


BASE_URL = "https://files.tmdb.org/p/exports"


def get_export():
    today = datetime.now(timezone.utc).date()

    # Try today's export, then yesterday's.
    for offset in range(2):
        date = today - timedelta(days=offset)

        filename = f"movie_ids_{date.strftime('%m_%d_%Y')}.json.gz"

        url = f"{BASE_URL}/{filename}"

        print(f"Requesting: {filename}")

        response = requests.get(url, timeout=180)

        if response.status_code == 404:
            continue

        response.raise_for_status()

        return filename, response.content

    raise RuntimeError("No recent movie export available")


def main():
    filename, compressed = get_export()

    records = [
        json.loads(line)
        for line in gzip.decompress(compressed).splitlines()
        if line.strip()
    ]

    adult_flags = Counter(record.get("adult") for record in records)

    video_flags = Counter(record.get("video") for record in records)

    unique_ids = {record["id"] for record in records}

    popularity = [
        record["popularity"]
        for record in records
        if isinstance(record.get("popularity"), (int, float))
    ]

    candidates = [
        record
        for record in records
        if record.get("adult") is False and record.get("video") is False
    ]

    print("\nCATALOG SUMMARY")
    print("-" * 50)

    print(f"Export: {filename}")
    print(f"Total records: {len(records):,}")
    print(f"Unique IDs: {len(unique_ids):,}")
    print(f"Duplicate IDs: {len(records) - len(unique_ids):,}")

    print("\nADULT FLAGS")
    print("-" * 50)

    for flag, count in adult_flags.items():
        print(f"{flag}: {count:,}")

    print("\nVIDEO FLAGS")
    print("-" * 50)

    for flag, count in video_flags.items():
        print(f"{flag}: {count:,}")

    print("\nPRELIMINARY FILTERING")
    print("-" * 50)

    print(f"Candidates after flag filtering: {len(candidates):,}")
    print(f"Excluded records: {len(records) - len(candidates):,}")

    print("\nPOPULARITY DISTRIBUTION")
    print("-" * 50)

    if popularity:
        print(f"Minimum: {min(popularity):.4f}")
        print(f"Median: {median(popularity):.4f}")
        print(f"Maximum: {max(popularity):.4f}")

    ranges = [
        (0, 1),
        (1, 5),
        (5, 10),
        (10, 25),
        (25, 50),
        (50, 100),
        (100, float("inf")),
    ]

    for lower, upper in ranges:
        count = sum(lower <= value < upper for value in popularity)

        print(f"{lower:>3} - {upper:<5}: {count:,}")

    print("\nEXAMPLE EXPORT RECORD")

    if records:
        print(json.dumps(records[0], indent=2))


if __name__ == "__main__":
    main()
