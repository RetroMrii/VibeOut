import gzip
import json

from collections import Counter
from datetime import datetime, timezone, timedelta
from statistics import median

import requests

from inspect_tmdb import BASE_URL, HEADERS


EXPORT_URL = "https://files.tmdb.org/p/exports"


def get_tv_export():
    today = datetime.now(timezone.utc).date()

    for offset in range(2):
        date = today - timedelta(days=offset)

        filename = f"tv_series_ids_{date.strftime('%m_%d_%Y')}.json.gz"

        print(f"Requesting: {filename}")

        response = requests.get(
            f"{EXPORT_URL}/{filename}",
            timeout=180,
        )

        if response.status_code == 404:
            continue

        response.raise_for_status()

        return filename, response.content

    raise RuntimeError("No recent TV series export available")


def get_tv_show(show_id):
    response = requests.get(
        f"{BASE_URL}/tv/{show_id}",
        headers=HEADERS,
        params={
            "language": "en-US",
            "append_to_response": ("content_ratings,keywords,external_ids"),
        },
        timeout=30,
    )

    response.raise_for_status()

    return response.json()


def inspect_catalog():
    filename, compressed = get_tv_export()

    records = [
        json.loads(line)
        for line in gzip.decompress(compressed).splitlines()
        if line.strip()
    ]

    unique_ids = {record["id"] for record in records}

    adult_flags = Counter(record.get("adult") for record in records)

    popularity = [
        record["popularity"]
        for record in records
        if isinstance(record.get("popularity"), (int, float))
    ]

    print("\nTV SERIES CATALOG")
    print("-" * 50)

    print(f"Export: {filename}")
    print(f"Total records: {len(records):,}")
    print(f"Unique IDs: {len(unique_ids):,}")
    print(f"Duplicate IDs: {len(records) - len(unique_ids):,}")
    print(f"Adult flags: {dict(adult_flags)}")

    if popularity:
        print(f"Minimum popularity: {min(popularity):.4f}")
        print(f"Median popularity: {median(popularity):.4f}")
        print(f"Maximum popularity: {max(popularity):.4f}")

    print("\nPOPULARITY DISTRIBUTION")

    ranges = [
        (0, 0.1),
        (0.1, 1),
        (1, 5),
        (5, 10),
        (10, 25),
        (25, float("inf")),
    ]

    for lower, upper in ranges:
        count = sum(lower <= value < upper for value in popularity)

        print(f"{lower:>5} - {upper:<5}: {count:,}")

    if records:
        print("\nEXAMPLE EXPORT RECORD")
        print(json.dumps(records[0], indent=2))


def inspect_show(show_id):
    show = get_tv_show(show_id)

    certifications = {}

    for entry in show.get("content_ratings", {}).get("results", []):
        country = entry.get("iso_3166_1")
        rating = entry.get("rating")

        if country and rating:
            certifications.setdefault(country, []).append(rating)

    summary = {
        "id": show.get("id"),
        "name": show.get("name"),
        "original_name": show.get("original_name"),
        "original_language": show.get("original_language"),
        "spoken_languages": [
            lang["english_name"] for lang in show.get("spoken_languages", [])
        ],
        "first_air_date": show.get("first_air_date"),
        "last_air_date": show.get("last_air_date"),
        "status": show.get("status"),
        "type": show.get("type"),
        "episode_run_time": show.get("episode_run_time"),
        "number_of_episodes": show.get("number_of_episodes"),
        "number_of_seasons": show.get("number_of_seasons"),
        "genres": [genre["name"] for genre in show.get("genres", [])],
        "overview": show.get("overview"),
        "adult": show.get("adult"),
        "popularity": show.get("popularity"),
        "vote_average": show.get("vote_average"),
        "vote_count": show.get("vote_count"),
        "keywords": [
            keyword["name"] for keyword in show.get("keywords", {}).get("results", [])
        ],
        "certifications": {
            country: certifications.get(country) for country in ("US", "GB", "IL")
        },
        "total_certification_countries": len(certifications),
        "external_ids": show.get("external_ids"),
    }

    print("\nTV SERIES METADATA")
    print("-" * 50)

    print(
        json.dumps(
            summary,
            indent=2,
            ensure_ascii=False,
        )
    )


def main():
    inspect_catalog()

    # Game of Thrones
    inspect_show(1399)


if __name__ == "__main__":
    main()
