import hashlib
import json
import os
import time

from collections import Counter

import requests


BASE_URL = "https://api.podcastindex.org/api/1.0"

API_KEY = os.getenv("PODCASTINDEX_API_KEY")
API_SECRET = os.getenv("PODCASTINDEX_API_SECRET")

SESSION = requests.Session()

SAMPLE_SIZE = 30

SEARCH_GROUPS = {
    "English": [
        "The Yard",
    ],
}


def create_headers():
    timestamp = str(int(time.time()))

    signature = hashlib.sha1(
        f"{API_KEY}{API_SECRET}{timestamp}".encode("utf-8")
    ).hexdigest()

    return {
        "User-Agent": "VibeOut-POC/0.1",
        "X-Auth-Key": API_KEY,
        "X-Auth-Date": timestamp,
        "Authorization": signature,
    }


def api_request(endpoint, **params):
    response = SESSION.get(
        f"{BASE_URL}/{endpoint}",
        params=params,
        headers=create_headers(),
        timeout=30,
    )

    response.raise_for_status()

    payload = response.json()

    if str(payload.get("status")).lower() == "false":
        raise RuntimeError(payload.get("description", "API request failed"))

    return payload


def search_podcasts(query):
    payload = api_request(
        "search/byterm",
        q=query,
        max=SAMPLE_SIZE,
    )

    return payload.get("feeds", [])


def summarize_podcast(feed):
    return {
        "id": feed.get("id"),
        "title": feed.get("title"),
        "author": feed.get("author"),
        "description": feed.get("description"),
        "language": feed.get("language"),
        "categories": feed.get("categories"),
        "episode_count": feed.get("episodeCount"),
        "explicit": feed.get("explicit"),
        "feed_url": feed.get("url"),
        "website": feed.get("link"),
        "itunes_id": feed.get("itunesId"),
        "podcast_guid": feed.get("podcastGuid"),
        "last_update": feed.get("lastUpdateTime"),
        "last_crawl": feed.get("lastCrawlTime"),
    }


def is_present(value):
    if value is None:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    if isinstance(value, (dict, list)):
        return bool(value)

    return True


def analyze_coverage(records):
    if not records:
        print("No records collected")
        return

    fields = list(records[0])
    total = len(records)

    print("\nMETADATA COVERAGE")
    print("-" * 60)

    for field in fields:
        present = sum(is_present(record.get(field)) for record in records)

        print(f"{field:22} {present:4}/{total:<4} {present / total * 100:7.2f}%")


def analyze_languages(records):
    languages = Counter(record.get("language") or "Missing" for record in records)

    print("\nLANGUAGE DISTRIBUTION")
    print("-" * 50)

    for language, count in languages.most_common():
        print(f"{language:20} {count:5}")


def analyze_categories(records):
    categories = Counter(
        category
        for record in records
        for category in (record.get("categories") or {}).values()
    )

    print("\nTOP CATEGORIES")
    print("-" * 50)

    for category, count in categories.most_common(15):
        print(f"{category:25} {count:5}")


def inspect_group(name, queries):
    records = {}

    print(f"\n{'=' * 65}")
    print(name.upper())
    print("=" * 65)

    for query in queries:
        try:
            feeds = search_podcasts(query)

            print(f"Query: {query} | Returned: {len(feeds)}")

            for feed in feeds:
                feed_id = feed.get("id")

                if feed_id is not None:
                    records[feed_id] = summarize_podcast(feed)

        except (requests.RequestException, RuntimeError, ValueError) as error:
            print(f"FAILED: {query} - {error}")

        time.sleep(2)

    sample = list(records.values())

    print(f"\nUnique shows: {len(sample)}")

    analyze_coverage(sample)
    analyze_languages(sample)
    analyze_categories(sample)

    if sample:
        print("\nEXAMPLE SHOW")
        print(
            json.dumps(
                sample[0],
                indent=2,
                ensure_ascii=False,
            )
        )

        print("\nSAMPLE TITLES")

        for show in sample[:10]:
            print(
                f"{show['title']} | "
                f"Language: {show['language']} | "
                f"Episodes: {show['episode_count']}"
            )

    return sample


def main():
    if not API_KEY or not API_SECRET:
        raise RuntimeError("Podcast Index API credentials are missing")

    all_records = {}

    for name, queries in SEARCH_GROUPS.items():
        records = inspect_group(name, queries)

        for record in records:
            all_records[record["id"]] = record

    sample = list(all_records.values())

    print("\nOVERALL SUMMARY")
    print("=" * 65)

    print(f"Unique podcast shows: {len(sample)}")

    analyze_coverage(sample)
    analyze_languages(sample)
    analyze_categories(sample)


if __name__ == "__main__":
    main()
