import argparse
import json
import time

from collections import Counter, deque
from datetime import date, datetime, timezone
from pathlib import Path

import requests

from inspect_tmdb import BASE_URL, HEADERS


# ============================================================
# CONFIGURATION
# ============================================================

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

LANGUAGE_GROUPS = {
    "english": ["en"],
    "hebrew": ["he"],
    "arabic": ["ar"],
    "other": [
        "fr",
        "es",
        "de",
        "it",
        "ja",
        "ko",
        "zh",
        "hi",
        "tr",
        "ru",
        "pt",
        "fa",
    ],
}

SORT_ORDERS = [
    "popularity.desc",
    "vote_count.desc",
    "primary_release_date.asc",
    "primary_release_date.desc",
]

REQUEST_DELAY = 0.25
MAX_RETRIES = 5
CUTOFF_DATE = date.today().isoformat()

BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "raw" / "movies"
OUTPUT_DIR = BASE_DIR / "outputs" / "movies"

DATASET_PATH = RAW_DIR / "movies.jsonl"
REPORT_PATH = OUTPUT_DIR / "collection_report.json"

SESSION = requests.Session()
SESSION.headers.update(HEADERS)


# ============================================================
# API CLIENT
# ============================================================


def api_request(endpoint, params=None):
    url = f"{BASE_URL.rstrip('/')}/{endpoint.lstrip('/')}"

    for attempt in range(MAX_RETRIES):
        try:
            response = SESSION.get(
                url,
                params=params,
                timeout=30,
            )

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "5")

                try:
                    delay = float(retry_after)
                except ValueError:
                    delay = 5

                print(f"Rate limited. Retrying in {delay}s.")
                time.sleep(max(delay, 1))
                continue

            response.raise_for_status()

            payload = response.json()

            time.sleep(REQUEST_DELAY)

            return payload

        except (requests.RequestException, ValueError) as error:
            response = getattr(error, "response", None)

            status = response.status_code if response is not None else None

            if status in (400, 401, 403, 404):
                raise

            if attempt == MAX_RETRIES - 1:
                raise

            delay = 2**attempt

            print(f"Request failed. Retrying in {delay}s.")

            time.sleep(delay)

    raise RuntimeError("API retry limit exceeded")


def discover_movies(language, sort_order, page):
    return api_request(
        "discover/movie",
        {
            "with_original_language": language,
            "sort_by": sort_order,
            "include_adult": "false",
            "include_video": "false",
            "primary_release_date.lte": CUTOFF_DATE,
            "language": "en-US",
            "page": page,
        },
    )


def get_movie(movie_id):
    return api_request(
        f"movie/{movie_id}",
        {
            "language": "en-US",
            "append_to_response": ("release_dates,keywords,external_ids"),
        },
    )


# ============================================================
# VALIDATION
# ============================================================


def rejection_reason(movie, group):
    if not movie.get("id"):
        return "missing_id"

    if movie.get("adult") is not False:
        return "adult_flag_missing_or_true"

    if movie.get("video") is True:
        return "video_record"

    if not (movie.get("title") or "").strip():
        return "missing_title"

    if movie.get("original_language") not in LANGUAGE_GROUPS[group]:
        return "language_mismatch"

    if not (movie.get("overview") or "").strip():
        return "missing_description"

    release_date = movie.get("release_date")

    if not release_date:
        return "missing_release_date"

    try:
        parsed_date = date.fromisoformat(release_date)
    except (ValueError, TypeError):
        return "invalid_release_date"

    if parsed_date > date.fromisoformat(CUTOFF_DATE):
        return "unreleased_movie"

    return None


def is_present(value):
    if value is None:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    if isinstance(value, (list, dict)):
        return bool(value)

    return True


# ============================================================
# NORMALIZATION
# ============================================================


def normalize_movie(movie, group, discovery):
    release_data = movie.get("release_dates") or {}
    keyword_data = movie.get("keywords") or {}

    certifications = {}

    for country in release_data.get("results", []):
        country_code = country.get("iso_3166_1")

        ratings = sorted(
            {
                entry["certification"].strip()
                for entry in country.get("release_dates", [])
                if (entry.get("certification") or "").strip()
            }
        )

        if ratings and country_code:
            certifications[country_code] = ratings

    runtime = movie.get("runtime")

    if not isinstance(runtime, (int, float)) or runtime <= 0:
        runtime = None

    return {
        "id": f"tmdb_movie_{movie['id']}",
        "source": "TMDB",
        "source_id": movie["id"],
        "media_type": "movie",
        "language_group": group,
        "title": movie.get("title"),
        "original_title": movie.get("original_title"),
        "original_language": movie.get("original_language"),
        "spoken_languages": sorted(
            {
                language["iso_639_1"]
                for language in movie.get("spoken_languages", [])
                if language.get("iso_639_1")
            }
        ),
        "release_date": movie.get("release_date") or None,
        "duration_minutes": runtime,
        "genres": [
            genre["name"] for genre in movie.get("genres", []) if genre.get("name")
        ],
        "description": movie.get("overview") or None,
        "keywords": [
            keyword["name"]
            for keyword in keyword_data.get("keywords", [])
            if keyword.get("name")
        ],
        "popularity": movie.get("popularity"),
        "vote_average": movie.get("vote_average"),
        "vote_count": movie.get("vote_count"),
        "adult": movie.get("adult"),
        "video": movie.get("video"),
        "status": movie.get("status"),
        "certifications": certifications,
        "external_ids": {
            key: value
            for key, value in (movie.get("external_ids") or {}).items()
            if value
        },
        "discovery": discovery,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "recommendation_status": "unvalidated",
    }


# ============================================================
# DATASET STORAGE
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

    print(f"Loaded {len(records)} existing movies.")

    return records


def save_record(record):
    RAW_DIR.mkdir(parents=True, exist_ok=True)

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
# ROUND-ROBIN DISCOVERY
# ============================================================


def candidate_stream(group, max_pages):
    streams = deque(
        {
            "language": language,
            "sort_order": sort_order,
            "page": 1,
            "total_pages": None,
            "buffer": deque(),
        }
        for sort_order in SORT_ORDERS
        for language in LANGUAGE_GROUPS[group]
    )

    while streams:
        stream = streams.popleft()

        if not stream["buffer"]:
            page = stream["page"]
            total_pages = stream["total_pages"]

            if page > max_pages:
                continue

            if total_pages is not None and page > total_pages:
                continue

            payload = discover_movies(
                stream["language"],
                stream["sort_order"],
                page,
            )

            results = payload.get("results", [])

            if not results:
                continue

            stream["buffer"].extend((candidate, page) for candidate in results)

            stream["total_pages"] = min(
                payload.get("total_pages", 0),
                500,
            )

            stream["page"] += 1

        candidate, source_page = stream["buffer"].popleft()

        discovery = {
            "language": stream["language"],
            "sort_order": stream["sort_order"],
            "page": source_page,
        }

        streams.append(stream)

        yield candidate, discovery


# ============================================================
# COLLECTION
# ============================================================


def collect_group(
    group,
    target,
    records,
    max_pages,
    persist,
    rejected,
):
    existing_count = sum(
        record["language_group"] == group for record in records.values()
    )

    print(f"\n{'=' * 65}")
    print(f"{group.upper()} — target: {target}")
    print("=" * 65)

    print(f"Already collected: {existing_count}")

    if existing_count >= target:
        print("Target already reached.")
        return

    collected_count = existing_count

    seen = set(records)

    started = time.monotonic()

    for candidate, discovery in candidate_stream(
        group,
        max_pages,
    ):
        movie_id = candidate.get("id")

        if not movie_id:
            rejected["missing_id"] += 1
            continue

        if movie_id in seen:
            continue

        seen.add(movie_id)

        reason = rejection_reason(candidate, group)

        if reason:
            rejected[reason] += 1
            continue

        try:
            movie = get_movie(movie_id)

        except requests.HTTPError as error:
            status = error.response.status_code

            if status == 404:
                rejected["movie_not_found"] += 1
                continue

            raise

        reason = rejection_reason(movie, group)

        if reason:
            rejected[reason] += 1
            continue

        if movie.get("status") not in (None, "Released"):
            rejected["not_released_status"] += 1
            continue

        record = normalize_movie(
            movie,
            group,
            discovery,
        )

        if persist:
            save_record(record)

        records[movie_id] = record

        collected_count += 1

        print(
            f"[{collected_count}/{target}] "
            f"{record['title']} | "
            f"{record['original_language']} | "
            f"{record['release_date']}"
        )

        if collected_count >= target:
            break

    elapsed = time.monotonic() - started

    print(f"\nCollected: {collected_count}/{target}")
    print(f"Elapsed: {elapsed / 60:.2f} minutes")

    if collected_count < target:
        print(f"WARNING: Target shortfall of {target - collected_count} movies.")

    if rejected:
        print("\nRejected candidates:")

        for reason, count in rejected.most_common():
            print(f"  {reason}: {count}")


# ============================================================
# COVERAGE ANALYSIS
# ============================================================


def calculate_coverage(records):
    fields = [
        "title",
        "original_language",
        "spoken_languages",
        "release_date",
        "duration_minutes",
        "genres",
        "description",
        "keywords",
        "certifications",
        "popularity",
        "external_ids",
    ]

    total = len(records)

    coverage = {}

    for field in fields:
        present = sum(is_present(record.get(field)) for record in records)

        coverage[field] = {
            "present": present,
            "missing": total - present,
            "total": total,
            "percentage": round(present / total * 100, 2) if total else 0,
        }

    return coverage


def report_coverage(records):
    if not records:
        print("No records collected.")
        return

    print("\nMETADATA COVERAGE")
    print("-" * 60)

    coverage = calculate_coverage(records)

    for field, result in coverage.items():
        print(
            f"{field:25} "
            f"{result['present']:5}/"
            f"{result['total']:<5} "
            f"{result['percentage']:7.2f}%"
        )


def popularity_distribution(records):
    bins = {
        "missing": 0,
        "0-0.1": 0,
        "0.1-1": 0,
        "1-5": 0,
        "5-10": 0,
        "10-25": 0,
        "25+": 0,
    }

    for record in records:
        value = record.get("popularity")

        if not isinstance(value, (int, float)):
            bins["missing"] += 1

        elif value < 0:
            bins["missing"] += 1

        elif value < 0.1:
            bins["0-0.1"] += 1

        elif value < 1:
            bins["0.1-1"] += 1

        elif value < 5:
            bins["1-5"] += 1

        elif value < 10:
            bins["5-10"] += 1

        elif value < 25:
            bins["10-25"] += 1

        else:
            bins["25+"] += 1

    return bins


# ============================================================
# FINAL REPORT
# ============================================================


def generate_report(records, targets, rejected, persist):
    records = list(records.values())

    groups = Counter(record["language_group"] for record in records)

    languages = Counter(record["original_language"] for record in records)

    decades = Counter(
        f"{int(record['release_date'][:4]) // 10 * 10}s"
        for record in records
        if record.get("release_date")
    )

    genres = Counter(genre for record in records for genre in record.get("genres", []))

    discovery_sources = Counter(
        record.get("discovery", {}).get("sort_order", "unknown") for record in records
    )

    popularity = popularity_distribution(records)

    target_total = sum(targets.values())

    print(f"\n{'=' * 65}")
    print("OVERALL COLLECTION SUMMARY")
    print("=" * 65)

    print(f"Target: {target_total}")
    print(f"Collected: {len(records)}")
    print(f"Unique IDs: {len({r['id'] for r in records})}")

    print("\nLANGUAGE GROUPS")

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

    print("\nORIGINAL LANGUAGES")

    for language, count in languages.most_common():
        print(f"{language:15} {count}")

    print("\nPOPULARITY DISTRIBUTION")

    for label, count in popularity.items():
        print(f"{label:15} {count}")

    print("\nRELEASE DECADES")

    for decade, count in sorted(decades.items()):
        print(f"{decade:15} {count}")

    print("\nTOP GENRES")

    for genre, count in genres.most_common(15):
        print(f"{genre:25} {count}")

    print("\nDISCOVERY SOURCES")

    for source, count in discovery_sources.most_common():
        print(f"{source:30} {count}")

    print("\nREJECTIONS — CURRENT RUN")

    for group, reasons in rejected.items():
        print(f"\n{group.upper()}")

        for reason, count in reasons.most_common():
            print(f"  {reason}: {count}")

    report_coverage(records)

    report = {
        "source": "TMDB",
        "media_type": "movie",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "release_cutoff": CUTOFF_DATE,
        "target_total": target_total,
        "collected_total": len(records),
        "unique_ids": len({record["id"] for record in records}),
        "language_groups": group_report,
        "original_languages": dict(languages),
        "popularity_distribution": popularity,
        "release_decades": dict(decades),
        "genres": dict(genres),
        "discovery_sources": dict(discovery_sources),
        "metadata_coverage": calculate_coverage(records),
        "coverage_by_group": {
            group: calculate_coverage(
                [record for record in records if record["language_group"] == group]
            )
            for group in targets
        },
        "rejections_current_run": {
            group: dict(reasons) for group, reasons in rejected.items()
        },
        "recommendation_status": "unvalidated",
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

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
    parser = argparse.ArgumentParser(description="VibeOut TMDB movie acquisition")

    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Collect only 20 movies",
    )

    parser.add_argument(
        "--persist",
        action="store_true",
        help="Save and resume the JSONL dataset",
    )

    parser.add_argument(
        "--max-pages",
        type=int,
        default=500,
        choices=range(1, 501),
        metavar="1-500",
    )

    args = parser.parse_args()

    targets = SMOKE_TARGETS if args.smoke else TARGETS

    records = load_existing_records() if args.persist else {}

    rejected = {group: Counter() for group in targets}

    print("=" * 65)
    print("VIBEOUT — TMDB MOVIE ACQUISITION")
    print("=" * 65)

    print(f"Target: {sum(targets.values())} movies")
    print(f"Release cutoff: {CUTOFF_DATE}")
    print(f"Maximum pages per stream: {args.max_pages}")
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
                persist=args.persist,
                rejected=rejected[group],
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
            args.persist,
        )

        elapsed = time.monotonic() - started

        print(f"\nTotal execution time: {elapsed / 60:.2f} minutes")

    if completed:
        groups = Counter(record["language_group"] for record in records.values())

        if all(groups[group] >= target for group, target in targets.items()):
            print("\nALL COLLECTION TARGETS REACHED.")
        else:
            print("\nCOLLECTION FINISHED WITH SHORTFALLS.")


if __name__ == "__main__":
    main()
