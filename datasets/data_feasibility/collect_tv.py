
import argparse
import json
import time

from collections import Counter, deque
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import median

import requests

from collect_movies import (
    api_request,
    is_present,
    popularity_distribution,
)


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
        "fr", "es", "de", "it",
        "ja", "ko", "zh", "hi",
        "tr", "ru", "pt", "fa",
    ],
}

CUTOFF_DATE = date.today().isoformat()

# Each stream contributes incrementally.
# Bounded periods avoid excessive historical concentration.

DISCOVERY_STRATEGIES = [
    {
        "name": "popular",
        "sort_by": "popularity.desc",
    },
    {
        "name": "most_voted",
        "sort_by": "vote_count.desc",
    },
    {
        "name": "classic",
        "sort_by": "popularity.desc",
        "first_air_date.gte": "1950-01-01",
        "first_air_date.lte": "1999-12-31",
    },
    {
        "name": "2000s",
        "sort_by": "popularity.desc",
        "first_air_date.gte": "2000-01-01",
        "first_air_date.lte": "2009-12-31",
    },
    {
        "name": "2010s",
        "sort_by": "popularity.desc",
        "first_air_date.gte": "2010-01-01",
        "first_air_date.lte": "2019-12-31",
    },
    {
        "name": "recent",
        "sort_by": "popularity.desc",
        "first_air_date.gte": "2020-01-01",
    },
]

BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "raw" / "tv"
OUTPUT_DIR = BASE_DIR / "outputs" / "tv"

DATASET_PATH = RAW_DIR / "tv_series.jsonl"
REPORT_PATH = OUTPUT_DIR / "collection_report.json"


# ============================================================
# API CLIENT
# ============================================================

def discover_tv(language, strategy, page):
    params = {
        "with_original_language": language,
        "include_adult": "false",
        "include_null_first_air_dates": "false",
        "first_air_date.lte": CUTOFF_DATE,
        "language": "en-US",
        "page": page,
    }

    params.update({
        key: value
        for key, value in strategy.items()
        if key != "name"
    })

    params["first_air_date.lte"] = min(
        params["first_air_date.lte"],
        CUTOFF_DATE,
    )

    return api_request(
        "discover/tv",
        params,
    )


def get_tv_show(tv_id):
    return api_request(
        f"tv/{tv_id}",
        {
            "language": "en-US",
            "append_to_response": (
                "content_ratings,keywords,external_ids"
            ),
        },
    )


# ============================================================
# VALIDATION
# ============================================================

def rejection_reason(show, group, detailed=False):
    if not show.get("id"):
        return "missing_id"

    # Discovery responses may omit the adult field.
    # Require an explicit false value on detailed records.

    if show.get("adult") is True:
        return "adult_content"

    if detailed and show.get("adult") is not False:
        return "adult_flag_missing_or_invalid"

    if not (show.get("name") or "").strip():
        return "missing_title"

    if show.get("original_language") not in LANGUAGE_GROUPS[group]:
        return "language_mismatch"

    if not (show.get("overview") or "").strip():
        return "missing_description"

    first_air_date = show.get("first_air_date")

    if not first_air_date:
        return "missing_first_air_date"

    try:
        parsed_date = date.fromisoformat(first_air_date)

    except (TypeError, ValueError):
        return "invalid_first_air_date"

    if parsed_date > date.fromisoformat(CUTOFF_DATE):
        return "unreleased_series"

    if detailed:
        status = show.get("status")

        if status in (
            "Planned",
            "In Production",
            "Pilot",
        ):
            return "unreleased_status"

        if (
            status == "Canceled"
            and show.get("number_of_episodes") == 0
        ):
            return "canceled_before_release"

    return None


def positive_number(value):
    if (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and value > 0
    ):
        return value

    return None


# ============================================================
# NORMALIZATION
# ============================================================

def normalize_tv(show, group, discovery):
    rating_data = show.get("content_ratings") or {}
    keyword_data = show.get("keywords") or {}

    certifications = {}

    for entry in rating_data.get("results", []):
        country = entry.get("iso_3166_1")
        rating = (entry.get("rating") or "").strip()

        if country and rating:
            certifications.setdefault(
                country, set()
            ).add(rating)

    certifications = {
        country: sorted(ratings)
        for country, ratings in certifications.items()
    }

    runtimes = sorted({
        runtime
        for runtime in (
            show.get("episode_run_time") or []
        )
        if positive_number(runtime) is not None
    })

    last_episode = show.get("last_episode_to_air") or {}

    last_episode_runtime = positive_number(
        last_episode.get("runtime")
    )

    # Do not treat a single episode as a verified
    # series-wide typical runtime.

    duration_minutes = (
        median(runtimes)
        if runtimes
        else None
    )

    return {
        "id": f"tmdb_tv_{show['id']}",
        "source": "TMDB",
        "source_id": show["id"],
        "media_type": "tv_series",
        "language_group": group,

        "title": show.get("name"),
        "original_title": show.get("original_name"),
        "original_language": show.get("original_language"),

        "spoken_languages": sorted({
            language["iso_639_1"]
            for language in (
                show.get("spoken_languages") or []
            )
            if language.get("iso_639_1")
        }),

        "release_date": show.get("first_air_date") or None,
        "first_air_date": show.get("first_air_date") or None,
        "last_air_date": show.get("last_air_date") or None,

        "duration_minutes": duration_minutes,
        "episode_runtimes_minutes": runtimes,

        "duration_source": (
            "tmdb_reported_episode_runtimes"
            if runtimes
            else None
        ),

        "last_episode_runtime_minutes": last_episode_runtime,

        "number_of_episodes": positive_number(
            show.get("number_of_episodes")
        ),

        "number_of_seasons": positive_number(
            show.get("number_of_seasons")
        ),

        "status": show.get("status"),
        "series_type": show.get("type"),
        "in_production": show.get("in_production"),

        "genres": [
            genre["name"]
            for genre in (show.get("genres") or [])
            if genre.get("name")
        ],

        "description": show.get("overview") or None,

        "keywords": [
            keyword["name"]
            for keyword in keyword_data.get("results", [])
            if keyword.get("name")
        ],

        "popularity": show.get("popularity"),
        "vote_average": show.get("vote_average"),
        "vote_count": show.get("vote_count"),

        "adult": show.get("adult"),
        "certifications": certifications,

        "origin_countries": show.get("origin_country") or [],

        "networks": [
            {
                "id": network.get("id"),
                "name": network.get("name"),
            }
            for network in (show.get("networks") or [])
            if network.get("name")
        ],

        "external_ids": {
            key: value
            for key, value in (
                show.get("external_ids") or {}
            ).items()
            if value
        },

        "discovery": discovery,

        "retrieved_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "recommendation_status": "unvalidated",
    }


# ============================================================
# STORAGE
# ============================================================

def load_existing_records():
    records = {}

    if not DATASET_PATH.exists():
        return records

    with DATASET_PATH.open(
        "r", encoding="utf-8"
    ) as file:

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

    print(f"Loaded {len(records)} existing TV series.")

    return records


def save_record(record):
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    with DATASET_PATH.open(
        "a", encoding="utf-8"
    ) as file:

        file.write(
            json.dumps(
                record,
                ensure_ascii=False,
            ) + "\n"
        )

        file.flush()


# ============================================================
# ROUND-ROBIN DISCOVERY
# ============================================================

def candidate_stream(group, max_pages):
    streams = deque(
        {
            "language": language,
            "strategy": strategy,
            "page": 1,
            "total_pages": None,
            "buffer": deque(),
        }
        for strategy in DISCOVERY_STRATEGIES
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

            payload = discover_tv(
                stream["language"],
                stream["strategy"],
                page,
            )

            results = payload.get("results", [])

            if not results:
                continue

            stream["buffer"].extend(
                (candidate, page)
                for candidate in results
            )

            stream["total_pages"] = min(
                payload.get("total_pages", 0),
                500,
            )

            stream["page"] += 1

        candidate, source_page = stream["buffer"].popleft()

        discovery = {
            "language": stream["language"],
            "strategy": stream["strategy"]["name"],
            "sort_order": stream["strategy"]["sort_by"],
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
        record["language_group"] == group
        for record in records.values()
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
        tv_id = candidate.get("id")

        if not tv_id:
            rejected["missing_id"] += 1
            continue

        if tv_id in seen:
            continue

        seen.add(tv_id)

        reason = rejection_reason(
            candidate,
            group,
            detailed=False,
        )

        if reason:
            rejected[reason] += 1
            continue

        try:
            show = get_tv_show(tv_id)

        except requests.HTTPError as error:
            status = error.response.status_code

            if status == 404:
                rejected["series_not_found"] += 1
                continue

            raise

        reason = rejection_reason(
            show,
            group,
            detailed=True,
        )

        if reason:
            rejected[reason] += 1
            continue

        record = normalize_tv(
            show,
            group,
            discovery,
        )

        if persist:
            save_record(record)

        records[tv_id] = record

        collected_count += 1

        runtime = record["duration_minutes"]

        runtime_label = (
            f"{runtime} min"
            if runtime is not None
            else "runtime missing"
        )

        print(
            f"[{collected_count}/{target}] "
            f"{record['title']} | "
            f"{record['original_language']} | "
            f"{record['release_date']} | "
            f"{runtime_label}"
        )

        if collected_count >= target:
            break

    elapsed = time.monotonic() - started

    print(f"\nCollected: {collected_count}/{target}")
    print(f"Elapsed: {elapsed / 60:.2f} minutes")

    if collected_count < target:
        print(
            f"WARNING: Target shortfall of "
            f"{target - collected_count} TV series."
        )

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
        "last_air_date",
        "duration_minutes",
        "episode_runtimes_minutes",
        "last_episode_runtime_minutes",
        "number_of_episodes",
        "number_of_seasons",
        "status",
        "series_type",
        "genres",
        "description",
        "keywords",
        "certifications",
        "popularity",
        "origin_countries",
        "networks",
        "external_ids",
    ]

    total = len(records)
    coverage = {}

    for field in fields:
        present = sum(
            is_present(record.get(field))
            for record in records
        )

        coverage[field] = {
            "present": present,
            "missing": total - present,
            "total": total,
            "percentage": round(
                present / total * 100, 2
            ) if total else 0,
        }

    return coverage


def report_coverage(records):
    if not records:
        print("No records collected.")
        return

    print("\nMETADATA COVERAGE")
    print("-" * 70)

    coverage = calculate_coverage(records)

    for field, result in coverage.items():
        print(
            f"{field:32} "
            f"{result['present']:5}/"
            f"{result['total']:<5} "
            f"{result['percentage']:7.2f}%"
        )


def analyze_enrichment_candidates(records):
    missing_runtime = [
        record
        for record in records
        if record.get("duration_minutes") is None
    ]

    linked_to_tvmaze_candidates = [
        record
        for record in missing_runtime
        if (
            record.get("external_ids", {}).get("imdb_id")
            or
            record.get("external_ids", {}).get("tvdb_id")
        )
    ]

    last_episode_runtime_available = [
        record
        for record in missing_runtime
        if record.get(
            "last_episode_runtime_minutes"
        ) is not None
    ]

    return {
        "missing_series_runtime": len(missing_runtime),

        "missing_runtime_with_imdb_or_tvdb_id": len(
            linked_to_tvmaze_candidates
        ),

        "missing_runtime_with_last_episode_runtime": len(
            last_episode_runtime_available
        ),
    }


# ============================================================
# FINAL REPORT
# ============================================================

def generate_report(records, targets, rejected, persist):
    records = list(records.values())

    groups = Counter(
        record["language_group"]
        for record in records
    )

    languages = Counter(
        record["original_language"]
        for record in records
    )

    decades = Counter(
        f"{int(record['release_date'][:4]) // 10 * 10}s"
        for record in records
        if record.get("release_date")
    )

    genres = Counter(
        genre
        for record in records
        for genre in record.get("genres", [])
    )

    statuses = Counter(
        record.get("status") or "Unknown"
        for record in records
    )

    series_types = Counter(
        record.get("series_type") or "Unknown"
        for record in records
    )

    discovery_sources = Counter(
        record.get("discovery", {}).get(
            "strategy", "unknown"
        )
        for record in records
    )

    popularity = popularity_distribution(records)

    enrichment = analyze_enrichment_candidates(records)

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
            "completion_percentage": round(
                collected / target * 100, 2
            ),
        }

        print(
            f"{group:15} "
            f"{collected:5}/{target:<5} "
            f"{collected / target * 100:7.2f}%"
        )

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

    print("\nSERIES STATUS")

    for status, count in statuses.most_common():
        print(f"{status:25} {count}")

    print("\nSERIES TYPES")

    for series_type, count in series_types.most_common():
        print(f"{series_type:25} {count}")

    print("\nDISCOVERY SOURCES")

    for source, count in discovery_sources.most_common():
        print(f"{source:30} {count}")

    print("\nRUNTIME ENRICHMENT CANDIDATES")

    for field, count in enrichment.items():
        print(f"{field:45} {count}")

    print("\nREJECTIONS — CURRENT RUN")

    for group, reasons in rejected.items():
        print(f"\n{group.upper()}")

        for reason, count in reasons.most_common():
            print(f"  {reason}: {count}")

    report_coverage(records)

    report = {
        "source": "TMDB",
        "media_type": "tv_series",

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "release_cutoff": CUTOFF_DATE,

        "target_total": target_total,
        "collected_total": len(records),

        "unique_ids": len({
            record["id"]
            for record in records
        }),

        "language_groups": group_report,
        "original_languages": dict(languages),
        "popularity_distribution": popularity,
        "release_decades": dict(decades),
        "genres": dict(genres),
        "series_statuses": dict(statuses),
        "series_types": dict(series_types),
        "discovery_sources": dict(discovery_sources),

        "metadata_coverage": calculate_coverage(records),

        "coverage_by_group": {
            group: calculate_coverage([
                record
                for record in records
                if record["language_group"] == group
            ])
            for group in targets
        },

        "runtime_enrichment_candidates": enrichment,

        "rejections_current_run": {
            group: dict(reasons)
            for group, reasons in rejected.items()
        },

        "recommendation_status": "unvalidated",
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with REPORT_PATH.open(
        "w", encoding="utf-8"
    ) as file:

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
        description="VibeOut TMDB TV series acquisition"
    )

    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Collect only 20 TV series",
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

    records = (
        load_existing_records()
        if args.persist
        else {}
    )

    rejected = {
        group: Counter()
        for group in targets
    }

    print("=" * 65)
    print("VIBEOUT — TMDB TV SERIES ACQUISITION")
    print("=" * 65)

    print(f"Target: {sum(targets.values())} TV series")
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

        print(
            f"\nTotal execution time: "
            f"{elapsed / 60:.2f} minutes"
        )

    if completed:
        groups = Counter(
            record["language_group"]
            for record in records.values()
        )

        if all(
            groups[group] >= target
            for group, target in targets.items()
        ):
            print("\nALL COLLECTION TARGETS REACHED.")

        else:
            print("\nCOLLECTION FINISHED WITH SHORTFALLS.")


if __name__ == "__main__":
    main()
