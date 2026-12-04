import json
import os
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


MB_URL = "https://musicbrainz.org/ws/2"
AB_URL = "https://acousticbrainz.org/api/v1"

CONTACT = os.getenv("VIBEOUT_CONTACT_EMAIL")

if not CONTACT:
    raise RuntimeError("VIBEOUT_CONTACT_EMAIL is not configured")

HEADERS = {
    "User-Agent": f"VibeOut-POC/0.1 ({CONTACT})",
    "Accept": "application/json",
}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)

retry = Retry(
    total=4,
    backoff_factor=2,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"],
    respect_retry_after_header=True,
)

SESSION.mount(
    "https://",
    HTTPAdapter(max_retries=retry),
)


def search_recordings(title, artist):
    response = SESSION.get(
        f"{MB_URL}/recording",
        params={
            "query": (f'recording:"{title}" AND artist:"{artist}"'),
            "fmt": "json",
            "limit": 5,
        },
        headers=HEADERS,
        timeout=30,
    )

    response.raise_for_status()

    return response.json().get("recordings", [])


def get_recording(recording_id):
    response = SESSION.get(
        f"{MB_URL}/recording/{recording_id}",
        params={
            "fmt": "json",
            "inc": ("artist-credits+isrcs+genres+tags+ratings+releases+work-rels"),
        },
        headers=HEADERS,
        timeout=30,
    )

    response.raise_for_status()

    return response.json()


def get_acoustic_data(recording_id, level):
    response = SESSION.get(
        f"{AB_URL}/{recording_id}/{level}",
        headers=HEADERS,
        timeout=30,
    )

    if response.status_code == 404:
        return None

    response.raise_for_status()

    return response.json()


def summarize_recording(recording):
    return {
        "id": recording.get("id"),
        "title": recording.get("title"),
        "artists": [
            artist.get("name") for artist in recording.get("artist-credit", [])
        ],
        "duration_ms": recording.get("length"),
        "first_release_date": recording.get("first-release-date"),
        "video": recording.get("video"),
        "disambiguation": recording.get("disambiguation"),
        "isrcs": recording.get("isrcs"),
        "genres": recording.get("genres"),
        "tags": recording.get("tags"),
        "rating": recording.get("rating"),
        "returned_release_count": len(recording.get("releases", [])),
        "related_works": [
            {
                "id": relation["work"].get("id"),
                "title": relation["work"].get("title"),
            }
            for relation in recording.get("relations", [])
            if relation.get("work")
        ],
    }


def summarize_highlevel(data):
    if data is None:
        return None

    return {
        name: {
            "value": feature.get("value"),
            "probability": feature.get("probability"),
        }
        for name, feature in data.get("highlevel", {}).items()
        if isinstance(feature, dict)
    }


def summarize_lowlevel(data):
    if data is None:
        return None

    rhythm = data.get("rhythm", {})
    tonal = data.get("tonal", {})
    lowlevel = data.get("lowlevel", {})

    return {
        "bpm": rhythm.get("bpm"),
        "danceability": rhythm.get("danceability"),
        "key": tonal.get("key_key"),
        "scale": tonal.get("key_scale"),
        "average_loudness": lowlevel.get("average_loudness"),
        "available_sections": list(data),
    }


def main():
    recordings = search_recordings("Bohemian Rhapsody", "Queen")

    print("SEARCH RESULTS")
    print("-" * 50)

    if not recordings:
        raise RuntimeError("No recordings found")

    for index, recording in enumerate(recordings):
        print(
            f"{index}: {recording['title']} | "
            f"{recording.get('disambiguation', '')} | "
            f"{recording.get('length')} ms | "
            f"{recording['id']}"
        )

    index = int(input("\nSelect recording index: "))

    if not 0 <= index < len(recordings):
        raise ValueError("Invalid recording index")

    recording_id = recordings[index]["id"]

    time.sleep(2)

    recording = get_recording(recording_id)

    print("\nMUSICBRAINZ METADATA")
    print("-" * 50)

    print(
        json.dumps(
            summarize_recording(recording),
            indent=2,
            ensure_ascii=False,
        )
    )

    print("\nACOUSTICBRAINZ HIGH-LEVEL DATA")
    print("-" * 50)

    highlevel = get_acoustic_data(
        recording_id,
        "high-level",
    )

    print(
        json.dumps(
            summarize_highlevel(highlevel),
            indent=2,
            ensure_ascii=False,
        )
    )

    time.sleep(1.1)

    print("\nACOUSTICBRAINZ LOW-LEVEL DATA")
    print("-" * 50)

    lowlevel = get_acoustic_data(
        recording_id,
        "low-level",
    )

    print(
        json.dumps(
            summarize_lowlevel(lowlevel),
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
