import argparse
import json
import os
import random
import time

from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path

import requests

from inspect_music import SESSION, MB_URL


# ============================================================
# CONFIGURATION
# ============================================================

LB_URL = "https://api.listenbrainz.org/1"

LB_TOKEN = os.getenv("LISTENBRAINZ_TOKEN")

TARGETS = {
    "english": 2000,
    "hebrew": 600,
    "arabic": 600,
    "other": 800,
}

SMOKE_TARGETS = {
    "english": 10,
    "hebrew": 3,
    "arabic": 3,
    "other": 4,
}

COUNTRY_GROUPS = {
    "english": [
        "US",
        "GB",
        "CA",
        "AU",
        "IE",
        "NZ",
    ],
    "hebrew": [
        "IL",
    ],
    "arabic": [
        "EG",
        "LB",
        "SA",
        "JO",
        "PS",
        "SY",
        "IQ",
        "MA",
        "DZ",
        "TN",
        "AE",
        "KW",
        "BH",
        "QA",
        "OM",
        "YE",
        "SD",
        "LY",
    ],
    "other": [
        "FR",
        "ES",
        "DE",
        "IT",
        "JP",
        "KR",
        "CN",
        "IN",
        "TR",
        "RU",
        "BR",
        "PT",
        "IR",
        "MX",
    ],
}

ARTIST_PAGE_SIZE = 100
MAX_TRACKS_PER_ARTIST = 20
MB_REQUEST_DELAY = 1.2
LB_REQUEST_DELAY = 0.3
MAX_RETRIES = 4
RANDOM_SEED = 42

BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "raw" / "music"
OUTPUT_DIR = BASE_DIR / "outputs" / "music"

DATASET_PATH = RAW_DIR / "music.jsonl"
REPORT_PATH = OUTPUT_DIR / "collection_report.json"

LB_SESSION = requests.Session()

LB_SESSION.headers.update(
    {
        "Accept": "application/json",
        "User-Agent": "VibeOut-POC/0.1",
    }
)

if LB_TOKEN:
    LB_SESSION.headers["Authorization"] = f"Token {LB_TOKEN}"


# ============================================================
# API CLIENTS
# ============================================================


def request_json(
    session,
    url,
    params=None,
    delay=0,
):
    last_error = None

    for attempt in range(MAX_RETRIES):
        try:
            response = session.get(
                url,
                params=params,
                timeout=60,
            )

            time.sleep(delay)

            if response.status_code == 204:
                return None

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "5")

                try:
                    wait = float(retry_after)
                except ValueError:
                    wait = 5

                last_error = RuntimeError(f"Rate limited: {url}")

                print(f"Rate limited. Waiting {wait}s.")

                time.sleep(max(wait, 1))
                continue

            response.raise_for_status()

            try:
                return response.json()

            except ValueError as error:
                last_error = error

                print(f"\nInvalid JSON response ({attempt + 1}/{MAX_RETRIES})")

                print(f"Endpoint: {url}")
                print(f"Status: {response.status_code}")

                print(
                    "Content-Type:",
                    response.headers.get("Content-Type"),
                )

                print(f"Response size: {len(response.content)} bytes")

                print(f"Response preview: {response.text[:200]!r}")

        except requests.HTTPError as error:
            last_error = error

            status = error.response.status_code if error.response is not None else None

            if status in (400, 401, 403, 404):
                raise

            print(f"HTTP request failed: {status}")

        except requests.RequestException as error:
            last_error = error

            print(f"Network request failed: {type(error).__name__}")

        if attempt < MAX_RETRIES - 1:
            wait = 2 ** (attempt + 1)

            print(f"Retrying in {wait}s.")

            time.sleep(wait)

    raise RuntimeError(f"API retry limit exceeded: {url}") from last_error


def mb_request(endpoint, params=None):
    query = {
        "fmt": "json",
        **(params or {}),
    }

    return request_json(
        SESSION,
        f"{MB_URL.rstrip('/')}/{endpoint}",
        params=query,
        delay=MB_REQUEST_DELAY,
    )


def lb_request(endpoint):
    return request_json(
        LB_SESSION,
        f"{LB_URL}/{endpoint}",
        delay=LB_REQUEST_DELAY,
    )


# ============================================================
# ARTIST DISCOVERY
# ============================================================


def search_artists(country, offset):
    payload = mb_request(
        "artist",
        {
            "query": (f"country:{country} AND (type:person OR type:group)"),
            "limit": ARTIST_PAGE_SIZE,
            "offset": offset,
        },
    )

    return payload or {}


def get_top_recordings(artist_id):
    records = lb_request(f"popularity/top-recordings-for-artist/{artist_id}")

    if records is None:
        return []

    if not isinstance(records, list):
        raise ValueError("Unexpected ListenBrainz response")

    return records


def get_recording(recording_id):
    return mb_request(
        f"recording/{recording_id}",
        {
            "inc": ("artist-credits+isrcs+genres+tags+ratings+work-rels"),
        },
    )


def artist_stream(group, max_pages):
    streams = deque(
        {
            "country": country,
            "page": 0,
            "total": None,
            "buffer": deque(),
        }
        for country in COUNTRY_GROUPS[group]
    )

    rng = random.Random(RANDOM_SEED)

    seen_artists = set()

    while streams:
        stream = streams.popleft()

        if not stream["buffer"]:
            page = stream["page"]

            if page >= max_pages:
                continue

            offset = page * ARTIST_PAGE_SIZE

            if stream["total"] is not None and offset >= stream["total"]:
                continue

            payload = search_artists(
                stream["country"],
                offset,
            )

            artists = payload.get("artists", [])

            if not artists:
                continue

            stream["total"] = payload.get("count")

            rng.shuffle(artists)

            stream["buffer"].extend(artists)
            stream["page"] += 1

        artist = stream["buffer"].popleft()

        streams.append(stream)

        artist_id = artist.get("id")

        if not artist_id or artist_id in seen_artists:
            continue

        seen_artists.add(artist_id)

        yield artist, stream["country"]


# ============================================================
# LANGUAGE ENRICHMENT
# ============================================================

WORK_CACHE = {}


def get_work(work_id):
    if work_id not in WORK_CACHE:
        WORK_CACHE[work_id] = mb_request(f"work/{work_id}") or {}

    return WORK_CACHE[work_id]


def extract_works(recording, resolve_languages):
    works = {}

    languages = set()

    lookup_failures = 0

    for relation in recording.get("relations", []):
        work = relation.get("work") or {}

        work_id = work.get("id")

        if not work_id or work_id in works:
            continue

        item = {
            "id": work_id,
            "title": work.get("title"),
            "type": work.get("type"),
            "languages": work.get("languages") or [],
        }

        if resolve_languages:
            try:
                full_work = get_work(work_id)

                item["type"] = full_work.get("type")

                item["languages"] = full_work.get("languages") or []

            except requests.HTTPError as error:
                if error.response.status_code != 404:
                    raise

                lookup_failures += 1

        languages.update(language for language in item["languages"] if language)

        works[work_id] = item

    return (
        list(works.values()),
        sorted(languages),
        lookup_failures,
    )


# ============================================================
# VALIDATION
# ============================================================


def positive_number(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        return value

    return None


def is_present(value):
    if value is None:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    if isinstance(value, (list, dict)):
        return bool(value)

    return True


def rejection_reason(recording, discovery_record):
    if not recording.get("id"):
        return "missing_recording_id"

    if not (recording.get("title") or "").strip():
        return "missing_title"

    if recording.get("video") is True:
        return "video_recording"

    if not recording.get("artist-credit"):
        return "missing_artist_credit"

    duration = positive_number(recording.get("length")) or positive_number(
        discovery_record.get("length")
    )

    if duration is None:
        return "missing_duration"

    return None


# ============================================================
# NORMALIZATION
# ============================================================


def normalize_tags(entries):
    return [
        {
            "name": entry["name"],
            "count": entry.get("count"),
        }
        for entry in (entries or [])
        if entry.get("name")
    ]


def normalize_recording(
    recording,
    lb_record,
    artist,
    country,
    group,
    resolve_languages,
):
    duration_mb = positive_number(recording.get("length"))

    duration_lb = positive_number(lb_record.get("length"))

    duration = duration_mb or duration_lb

    artists = []

    for credit in recording.get("artist-credit", []):
        artist_data = credit.get("artist") or {}

        name = credit.get("name") or artist_data.get("name")

        if name:
            artists.append(
                {
                    "id": artist_data.get("id"),
                    "name": name,
                }
            )

    works, languages, failures = extract_works(
        recording,
        resolve_languages,
    )

    specific_languages = [
        language for language in languages if language not in {"und", "mul", "zxx"}
    ]

    if specific_languages:
        language_status = "work_level_evidence"

    elif languages == ["zxx"]:
        language_status = "work_has_no_linguistic_content"

    else:
        language_status = "unknown"

    genres = normalize_tags(recording.get("genres"))

    tags = normalize_tags(recording.get("tags"))

    rating = recording.get("rating") or {}

    return {
        "id": f"musicbrainz_{recording['id']}",
        "source": "MusicBrainz",
        "discovery_source": "ListenBrainz",
        "source_id": recording["id"],
        "media_type": "song",
        # Discovery groups are not verified languages.
        "language_group": group,
        "language_group_basis": ("artist_associated_country"),
        "title": recording.get("title"),
        "artists": artists,
        "disambiguation": (recording.get("disambiguation") or None),
        "release_date": (recording.get("first-release-date") or None),
        "release_name": lb_record.get("release_name"),
        "release_mbid": lb_record.get("release_mbid"),
        "duration_ms": duration,
        "duration_minutes": (
            round(duration / 60000, 3) if duration is not None else None
        ),
        "duration_source": (
            "MusicBrainz" if duration_mb is not None else "ListenBrainz"
        ),
        "lyrical_languages": specific_languages,
        "reported_work_languages": languages,
        "language_status": language_status,
        "related_works": works,
        "work_lookup_failures": failures,
        # Supplementary metadata has separate licensing
        # from MusicBrainz core factual metadata.
        "genres": [entry["name"] for entry in genres],
        "genre_votes": genres,
        "community_tags": tags,
        "rating": rating.get("value"),
        "rating_votes": rating.get("votes-count"),
        "total_listen_count": lb_record.get("total_listen_count"),
        "total_user_count": lb_record.get("total_user_count"),
        "video": recording.get("video"),
        # Neither provider establishes that the track
        # is free from explicit content.
        "explicit": None,
        "external_ids": {
            "isrcs": recording.get("isrcs") or [],
        },
        "discovery": {
            "artist_id": artist.get("id"),
            "artist_name": artist.get("name"),
            "artist_country": (artist.get("country") or country),
            "requested_country": country,
            "artist_type": artist.get("type"),
        },
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "recommendation_status": "unvalidated",
    }


# ============================================================
# STORAGE
# ============================================================


def load_existing_records():
    records = {}

    if not DATASET_PATH.exists():
        return records

    with DATASET_PATH.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)

            except json.JSONDecodeError as error:
                raise RuntimeError(
                    f"Invalid JSONL at line {line_number}. "
                    "Repair the dataset before resuming."
                ) from error

            records[record["source_id"]] = record

    print(f"Loaded {len(records)} existing recordings.")

    return records


def save_record(record):
    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    with DATASET_PATH.open("a", encoding="utf-8") as file:
        file.write(
            json.dumps(
                record,
                ensure_ascii=False,
            )
            + "\n"
        )

        file.flush()


# ============================================================
# COLLECTION
# ============================================================


def collect_group(
    group,
    target,
    records,
    max_pages,
    max_tracks,
    persist,
    resolve_languages,
    rejected,
    statistics,
):
    collected_count = sum(
        record["language_group"] == group for record in records.values()
    )

    artist_counts = Counter(
        record.get("discovery", {}).get("artist_id") for record in records.values()
    )

    seen = set(records)

    print(f"\n{'=' * 65}")
    print(f"{group.upper()} - target: {target}")
    print("=" * 65)

    print(f"Already collected: {collected_count}")

    if collected_count >= target:
        print("Target already reached.")
        return

    started = time.monotonic()

    for artist, country in artist_stream(
        group,
        max_pages,
    ):
        artist_id = artist["id"]

        if artist_counts[artist_id] >= max_tracks:
            continue

        statistics["artists_examined"] += 1

        try:
            tracks = get_top_recordings(artist_id)

        except requests.HTTPError as error:
            status = error.response.status_code

            if status in (400, 401, 403):
                raise

            if status == 404:
                tracks = []

            else:
                statistics["artist_lookup_failures"] += 1

                print(f"Skipping artist: {artist.get('name')} | HTTP {status}")

                continue

        except (
            requests.RequestException,
            RuntimeError,
            ValueError,
        ) as error:
            statistics["artist_lookup_failures"] += 1

            print(
                f"Skipping artist: {artist.get('name')} | {type(error).__name__}: {error}"
            )

            continue

        if not tracks:
            statistics["artists_without_recordings"] += 1
            continue

        statistics["artists_with_recordings"] += 1

        tracks = sorted(
            tracks,
            key=lambda track: track.get("total_listen_count") or 0,
            reverse=True,
        )

        print(
            f"\nArtist: {artist.get('name')} | "
            f"{country} | "
            f"{len(tracks)} available recordings"
        )

        # Examine additional tracks when candidates are
        # rejected, while limiting accepted contributions.

        for lb_record in tracks:
            if artist_counts[artist_id] >= max_tracks:
                break

            recording_id = lb_record.get("recording_mbid")

            if not recording_id:
                rejected["missing_recording_mbid"] += 1
                continue

            if recording_id in seen:
                statistics["duplicate_candidates"] += 1
                continue

            seen.add(recording_id)

            try:
                recording = get_recording(recording_id)

            except requests.HTTPError as error:
                status = error.response.status_code

                if status in (400, 401, 403):
                    raise

                if status == 404:
                    rejected["recording_not_found"] += 1

                else:
                    rejected["recording_lookup_failed"] += 1

                continue

            except (
                requests.RequestException,
                RuntimeError,
                ValueError,
            ) as error:
                rejected["recording_lookup_failed"] += 1

                print(f"Skipping recording: {recording_id} | {type(error).__name__}")

                continue

            if not recording:
                rejected["empty_recording_response"] += 1
                continue

            canonical_id = recording.get("id")

            if canonical_id in records:
                statistics["duplicate_candidates"] += 1
                continue

            reason = rejection_reason(
                recording,
                lb_record,
            )

            if reason:
                rejected[reason] += 1
                continue

            record = normalize_recording(
                recording=recording,
                lb_record=lb_record,
                artist=artist,
                country=country,
                group=group,
                resolve_languages=resolve_languages,
            )

            if persist:
                save_record(record)

            records[record["source_id"]] = record

            seen.add(record["source_id"])

            artist_counts[artist_id] += 1
            collected_count += 1

            print(
                f"[{collected_count}/{target}] "
                f"{record['title']} | "
                f"{record['duration_minutes']:.2f} min | "
                f"{record['total_user_count']} listeners"
            )

            if collected_count >= target:
                break

        if collected_count >= target:
            break

    elapsed = time.monotonic() - started

    print(f"\nCollected: {collected_count}/{target}")
    print(f"Elapsed: {elapsed / 60:.2f} minutes")

    if collected_count < target:
        print(f"WARNING: Target shortfall of {target - collected_count} recordings.")

    print("\nDISCOVERY STATISTICS")

    for field, value in statistics.items():
        print(f"{field:35} {value}")

    if rejected:
        print("\nREJECTED CANDIDATES")

        for reason, count in rejected.most_common():
            print(f"  {reason}: {count}")


# ============================================================
# COVERAGE ANALYSIS
# ============================================================


def calculate_coverage(records):
    fields = [
        "title",
        "artists",
        "release_date",
        "release_name",
        "release_mbid",
        "duration_minutes",
        "lyrical_languages",
        "related_works",
        "genres",
        "community_tags",
        "rating",
        "total_listen_count",
        "total_user_count",
        "explicit",
        "isrcs",
    ]

    total = len(records)

    coverage = {}

    for field in fields:
        present = 0

        for record in records:
            if field == "isrcs":
                value = record.get("external_ids", {}).get("isrcs")
            else:
                value = record.get(field)

            if is_present(value):
                present += 1

        coverage[field] = {
            "present": present,
            "missing": total - present,
            "total": total,
            "percentage": round(present / total * 100, 2) if total else 0,
        }

    return coverage


def report_coverage(records):
    if not records:
        print("No recordings collected.")
        return

    print("\nMETADATA COVERAGE")
    print("-" * 65)

    for field, result in calculate_coverage(records).items():
        print(
            f"{field:27} "
            f"{result['present']:5}/"
            f"{result['total']:<5} "
            f"{result['percentage']:7.2f}%"
        )


def listener_distribution(records):
    bins = {
        "missing": 0,
        "0": 0,
        "1-9": 0,
        "10-99": 0,
        "100-999": 0,
        "1000-9999": 0,
        "10000+": 0,
    }

    for record in records:
        value = record.get("total_user_count")

        if not isinstance(value, (int, float)):
            bins["missing"] += 1

        elif value < 0:
            bins["missing"] += 1

        elif value == 0:
            bins["0"] += 1

        elif value < 10:
            bins["1-9"] += 1

        elif value < 100:
            bins["10-99"] += 1

        elif value < 1000:
            bins["100-999"] += 1

        elif value < 10000:
            bins["1000-9999"] += 1

        else:
            bins["10000+"] += 1

    return bins


# ============================================================
# FINAL REPORT
# ============================================================


def generate_report(
    records,
    targets,
    rejected,
    discovery_statistics,
    persist,
):
    records = list(records.values())

    groups = Counter(record["language_group"] for record in records)

    countries = Counter(
        record.get("discovery", {}).get("artist_country", "Unknown")
        for record in records
    )

    artists = Counter(
        record.get("discovery", {}).get("artist_id")
        for record in records
        if record.get("discovery", {}).get("artist_id")
    )

    languages = Counter(
        language
        for record in records
        for language in set(record.get("lyrical_languages", []))
    )

    language_statuses = Counter(
        record.get("language_status", "unknown") for record in records
    )

    genres = Counter(
        genre for record in records for genre in set(record.get("genres", []))
    )

    tags = Counter(
        tag["name"]
        for record in records
        for tag in record.get("community_tags", [])
        if tag.get("name")
    )

    duration_sources = Counter(
        record.get("duration_source") or "Unknown" for record in records
    )

    decades = Counter()

    for record in records:
        release_date = record.get("release_date")

        if (
            isinstance(release_date, str)
            and len(release_date) >= 4
            and release_date[:4].isdigit()
        ):
            year = int(release_date[:4])

            decades[f"{year // 10 * 10}s"] += 1

        else:
            decades["Unknown"] += 1

    listeners = listener_distribution(records)

    target_total = sum(targets.values())

    print(f"\n{'=' * 65}")
    print("OVERALL COLLECTION SUMMARY")
    print("=" * 65)

    print(f"Target: {target_total}")
    print(f"Collected: {len(records)}")

    print(f"Unique IDs: {len({r['id'] for r in records})}")

    print(f"Unique discovery artists: {len(artists)}")

    print("\nDISCOVERY GROUPS")

    group_report = {}

    for group, target in targets.items():
        collected = groups[group]

        group_report[group] = {
            "target": target,
            "collected": collected,
            "shortfall": max(target - collected, 0),
            "completion_percentage": round(collected / target * 100, 2),
        }

        print(f"{group:15} {collected:5}/{target:<5} {collected / target * 100:7.2f}%")

    print("\nARTIST COUNTRIES")

    for country, count in countries.most_common():
        print(f"{country:15} {count}")

    print("\nDOCUMENTED WORK LANGUAGES")

    for language, count in languages.most_common():
        print(f"{language:15} {count}")

    if not languages:
        print("No specific work languages recorded.")

    print("\nLANGUAGE EVIDENCE STATUS")

    for status, count in language_statuses.most_common():
        print(f"{status:35} {count}")

    print("\nLISTENER DISTRIBUTION")

    for label, count in listeners.items():
        print(f"{label:15} {count}")

    print("\nRELEASE DECADES")

    for decade, count in sorted(decades.items()):
        print(f"{decade:15} {count}")

    print("\nDURATION SOURCES")

    for source, count in duration_sources.most_common():
        print(f"{source:20} {count}")

    print("\nTOP GENRES")

    for genre, count in genres.most_common(20):
        print(f"{genre:25} {count}")

    print("\nTOP COMMUNITY TAGS")

    for tag, count in tags.most_common(20):
        print(f"{tag:25} {count}")

    print("\nDISCOVERY STATISTICS")

    for group, statistics in discovery_statistics.items():
        print(f"\n{group.upper()}")

        for field, count in statistics.items():
            print(f"  {field:35} {count}")

    print("\nREJECTIONS - CURRENT RUN")

    for group, reasons in rejected.items():
        print(f"\n{group.upper()}")

        for reason, count in reasons.most_common():
            print(f"  {reason}: {count}")

    report_coverage(records)

    report = {
        "source": "MusicBrainz",
        "discovery_source": "ListenBrainz",
        "media_type": "song",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target_total": target_total,
        "collected_total": len(records),
        "unique_ids": len({record["id"] for record in records}),
        "unique_discovery_artists": len(artists),
        "discovery_groups": group_report,
        "language_group_basis": ("artist_associated_country"),
        "artist_countries": dict(countries),
        "documented_work_languages": dict(languages),
        "language_evidence_status": dict(language_statuses),
        "listener_distribution": listeners,
        "release_decades": dict(decades),
        "duration_sources": dict(duration_sources),
        "genres": dict(genres),
        "community_tags": dict(tags),
        "metadata_coverage": calculate_coverage(records),
        "coverage_by_group": {
            group: calculate_coverage(
                [record for record in records if record["language_group"] == group]
            )
            for group in targets
        },
        "discovery_statistics_current_run": {
            group: dict(statistics)
            for group, statistics in discovery_statistics.items()
        },
        "rejections_current_run": {
            group: dict(reasons) for group, reasons in rejected.items()
        },
        "recommendation_status": "unvalidated",
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    with REPORT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False,
        )

    if persist:
        print(f"\nDataset: {DATASET_PATH}")

    print(f"Report: {REPORT_PATH}")

    return report


# ============================================================
# MAIN
# ============================================================


def main():
    parser = argparse.ArgumentParser(
        description=("VibeOut ListenBrainz and MusicBrainz recording acquisition")
    )

    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Collect only 20 recordings",
    )

    parser.add_argument(
        "--persist",
        action="store_true",
        help="Save and resume the JSONL dataset",
    )

    parser.add_argument(
        "--resolve-languages",
        action="store_true",
        help=("Perform additional musical-work lookups for lyrical-language evidence"),
    )

    parser.add_argument(
        "--max-pages",
        type=int,
        default=50,
        help="Maximum artist search pages per country",
    )

    parser.add_argument(
        "--max-tracks-per-artist",
        type=int,
        default=MAX_TRACKS_PER_ARTIST,
    )

    args = parser.parse_args()

    if args.max_pages < 1:
        parser.error("--max-pages must be positive")

    if args.max_tracks_per_artist < 1:
        parser.error("--max-tracks-per-artist must be positive")

    if not LB_TOKEN:
        raise RuntimeError("LISTENBRAINZ_TOKEN is not configured")

    targets = SMOKE_TARGETS if args.smoke else TARGETS

    records = load_existing_records() if args.persist else {}

    rejected = {group: Counter() for group in targets}

    discovery_statistics = {group: Counter() for group in targets}

    print("=" * 65)
    print("VIBEOUT - MUSIC ACQUISITION")
    print("=" * 65)

    print(f"Target: {sum(targets.values())} recordings")

    print(f"Maximum accepted recordings per artist: {args.max_tracks_per_artist}")

    print(f"Maximum artist pages per country: {args.max_pages}")

    print(f"Resolve work languages: {args.resolve_languages}")

    print(f"Persistent storage: {args.persist}")

    started = time.monotonic()

    completed = False

    try:
        for group, target in targets.items():
            collect_group(
                group=group,
                target=target,
                records=records,
                max_pages=args.max_pages,
                max_tracks=args.max_tracks_per_artist,
                persist=args.persist,
                resolve_languages=args.resolve_languages,
                rejected=rejected[group],
                statistics=discovery_statistics[group],
            )

            group_records = [
                record
                for record in records.values()
                if record["language_group"] == group
            ]

            report_coverage(group_records)

        completed = True

    except KeyboardInterrupt:
        print("\nCollection interrupted.")

        if args.persist:
            print("Saved records can be resumed.")

    finally:
        generate_report(
            records,
            targets,
            rejected,
            discovery_statistics,
            args.persist,
        )

        elapsed = time.monotonic() - started

        print(f"\nTotal execution time: {elapsed / 60:.2f} minutes")

    if completed:
        groups = Counter(record["language_group"] for record in records.values())

        if all(groups[group] >= target for group, target in targets.items()):
            print("\nALL DISCOVERY TARGETS REACHED.")

        else:
            print("\nCOLLECTION FINISHED WITH SHORTFALLS.")


if __name__ == "__main__":
    main()
