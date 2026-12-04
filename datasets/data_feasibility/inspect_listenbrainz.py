import json
import time
import os
import requests

from inspect_music import SESSION, MB_URL


LB_URL = "https://api.listenbrainz.org/1"

LB_TOKEN = os.getenv("LISTENBRAINZ_TOKEN")

if not LB_TOKEN:
    raise RuntimeError("LISTENBRAINZ_TOKEN is not configured")

LB_HEADERS = {
    "Authorization": f"Token {LB_TOKEN}",
    "Accept": "application/json",
}

TRACKS_PER_ARTIST = 20

ARTISTS = {
    "English": [
        "Queen",
        "Adele",
        "Radiohead",
    ],
    "Hebrew": [
        "אייל גולן",
        "עומר אדם",
        "עידן רייכל",
    ],
    "Arabic": [
        "عمرو دياب",
        "فيروز",
        "نانسي عجرم",
    ],
}


def search_artist(name):
    response = SESSION.get(
        f"{MB_URL}/artist",
        params={
            "query": f'"{name}"',
            "fmt": "json",
            "limit": 10,
        },
        timeout=30,
    )

    response.raise_for_status()

    return response.json().get("artists", [])


def get_top_recordings(artist_id):
    response = SESSION.get(
        f"{LB_URL}/popularity/top-recordings-for-artist/{artist_id}",
        headers=LB_HEADERS,
        timeout=60,
    )

    print(f"HTTP status: {response.status_code}")
    print(f"Content type: {response.headers.get('Content-Type')}")

    if response.status_code == 204:
        return []

    response.raise_for_status()

    try:
        records = response.json()

    except ValueError:
        raise ValueError(f"Non-JSON response: {response.text[:300]}")

    if not isinstance(records, list):
        raise ValueError("Unexpected ListenBrainz response")

    return records


def is_present(value):
    if value is None:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    if isinstance(value, (list, dict)):
        return bool(value)

    if isinstance(value, (int, float)):
        return value > 0

    return True


def inspect_artist(name):
    artists = search_artist(name)

    if not artists:
        print("Artist not found")
        return []

    print("\nMatching artists:")

    for index, artist in enumerate(artists):
        print(
            f"{index}: {artist['name']} | "
            f"{artist.get('country', 'Unknown')} | "
            f"{artist.get('disambiguation', '')} | "
            f"{artist['id']}"
        )

    choice = input("Select artist index, or Enter to skip: ").strip()

    if not choice:
        return []

    index = int(choice)

    if not 0 <= index < len(artists):
        raise ValueError("Invalid artist index")

    artist = artists[index]

    time.sleep(2)

    records = get_top_recordings(artist["id"])

    sample = records[:TRACKS_PER_ARTIST]

    print(f"\nSelected artist: {artist['name']}")
    print(f"Returned recordings: {len(records)}")
    print(f"Sampled recordings: {len(sample)}")

    unique_ids = {
        record["recording_mbid"] for record in records if record.get("recording_mbid")
    }

    print(f"Unique recording IDs: {len(unique_ids)}")

    print("\nTOP RECORDINGS")
    print("-" * 70)

    for record in sample[:10]:
        print(
            f"{record.get('recording_name')} | "
            f"Listens: {record.get('total_listen_count')} | "
            f"Listeners: {record.get('total_user_count')}"
        )

    if sample:
        print("\nEXAMPLE RECORD")
        print(
            json.dumps(
                sample[0],
                indent=2,
                ensure_ascii=False,
            )
        )

    return sample


def analyze_coverage(records):
    if not records:
        print("No recordings collected")
        return

    fields = [
        "recording_mbid",
        "recording_name",
        "artist_name",
        "artist_mbids",
        "length",
        "release_mbid",
        "release_name",
        "total_listen_count",
        "total_user_count",
    ]

    total = len(records)

    print("\nMETADATA COVERAGE")
    print("-" * 60)

    for field in fields:
        present = sum(is_present(record.get(field)) for record in records)

        print(f"{field:25} {present:4}/{total:<4} {present / total * 100:7.2f}%")


def main():
    all_records = []

    for group, artists in ARTISTS.items():
        group_records = []

        print(f"\n{'=' * 70}")
        print(group.upper())
        print("=" * 70)

        for name in artists:
            print(f"\nSearching: {name}")

            try:
                records = inspect_artist(name)
                group_records.extend(records)

            except (requests.RequestException, ValueError) as error:
                print(f"FAILED: {name} - {error}")

            time.sleep(2)

        print(f"\n{group.upper()} SUMMARY")
        print("-" * 60)

        analyze_coverage(group_records)

        all_records.extend(group_records)

    print("\nOVERALL SUMMARY")
    print("-" * 60)

    print(f"Collected sample records: {len(all_records)}")

    unique_ids = {
        record["recording_mbid"]
        for record in all_records
        if record.get("recording_mbid")
    }

    print(f"Unique recording IDs: {len(unique_ids)}")

    analyze_coverage(all_records)


if __name__ == "__main__":
    main()
