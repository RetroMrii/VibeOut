import gzip
import json
import random
import time

from collections import defaultdict
from datetime import datetime, timezone

import requests

from inspect_tmdb_catalog import get_export
from inspect_tmdb import get_movie


RANDOM_SEED = 42
SAMPLE_PER_GROUP = 50
REQUEST_DELAY = 1

STRATA = [
    ("Very low", 0, 0.1),
    ("Low", 0.1, 1),
    ("Moderate", 1, 5),
    ("Elevated", 5, 10),
    ("High", 10, 25),
    ("Very high", 25, float("inf")),
]


def load_catalog():
    filename, compressed = get_export()

    records = [
        json.loads(line)
        for line in gzip.decompress(compressed).splitlines()
        if line.strip()
    ]

    print(f"Loaded export: {filename}")

    return [
        record
        for record in records
        if record.get("adult") is False and record.get("video") is False
    ]


def select_sample(records):
    rng = random.Random(RANDOM_SEED)

    groups = defaultdict(list)

    for record in records:
        popularity = record.get("popularity")

        if not isinstance(popularity, (int, float)):
            continue

        for name, lower, upper in STRATA:
            if lower <= popularity < upper:
                groups[name].append(record)
                break

    selected = []

    print("\nSAMPLING DISTRIBUTION")
    print("-" * 60)

    for name, _, _ in STRATA:
        population = groups[name]

        sample = rng.sample(population, min(SAMPLE_PER_GROUP, len(population)))

        print(f"{name:15} Population: {len(population):9,} Sample: {len(sample):3}")

        selected.extend((name, record) for record in sample)

    return selected


def extract_certifications(movie):
    certifications = defaultdict(set)

    countries = movie.get("release_dates", {}).get("results", [])

    for country in countries:
        code = country.get("iso_3166_1")

        for release in country.get("release_dates", []):
            rating = release.get("certification", "").strip()

            if code and rating:
                certifications[code].add(rating)

    return certifications


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def analyze_movie(movie):
    certifications = extract_certifications(movie)

    external_ids = movie.get("external_ids") or {}

    keywords = movie.get("keywords", {}).get("keywords", [])

    runtime = movie.get("runtime")

    return {
        "Identity": (movie.get("id") is not None and has_text(movie.get("title"))),
        "Original language": has_text(movie.get("original_language")),
        "Spoken languages": bool(movie.get("spoken_languages")),
        "Release date": has_text(movie.get("release_date")),
        "Runtime": (isinstance(runtime, (int, float)) and runtime > 0),
        "Genres": bool(movie.get("genres")),
        "Overview": has_text(movie.get("overview")),
        "Keywords": bool(keywords),
        "Any certification": bool(certifications),
        "US certification": bool(certifications.get("US")),
        "GB certification": bool(certifications.get("GB")),
        "IL certification": bool(certifications.get("IL")),
        "Audience rating": (
            (movie.get("vote_count") or 0) > 0 and movie.get("vote_average") is not None
        ),
        "IMDb ID": has_text(external_ids.get("imdb_id")),
        "Wikidata ID": has_text(external_ids.get("wikidata_id")),
        "Adult flag": isinstance(movie.get("adult"), bool),
    }


def print_coverage(results):
    if not results:
        print("No successful records")
        return

    fields = list(results[0]["coverage"])

    total = len(results)

    print("\nOVERALL METADATA COVERAGE")
    print("-" * 65)

    print(f"{'Field':25} {'Present':>9} {'Missing':>9} {'Coverage':>12}")

    for field in fields:
        present = sum(result["coverage"][field] for result in results)

        print(
            f"{field:25} {present:9} {total - present:9} {present / total * 100:11.2f}%"
        )


def print_group_coverage(results):
    print("\nCOVERAGE BY POPULARITY STRATUM")
    print("-" * 100)

    fields = [
        "Runtime",
        "Genres",
        "Overview",
        "Keywords",
        "Any certification",
    ]

    print(f"{'Group':15} {'Count':>6}" + "".join(f"{field:>18}" for field in fields))

    for name, _, _ in STRATA:
        group = [result for result in results if result["stratum"] == name]

        if not group:
            continue

        line = f"{name:15} {len(group):6}"

        for field in fields:
            count = sum(result["coverage"][field] for result in group)

            line += f"{count / len(group) * 100:17.2f}%"

        print(line)


def print_combined_coverage(results):
    scenarios = {
        "Identity": [
            "Identity",
        ],
        "+ Language + release date": [
            "Identity",
            "Original language",
            "Release date",
        ],
        "+ Runtime": [
            "Identity",
            "Original language",
            "Release date",
            "Runtime",
        ],
        "+ Overview": [
            "Identity",
            "Original language",
            "Release date",
            "Runtime",
            "Overview",
        ],
        "+ Genres": [
            "Identity",
            "Original language",
            "Release date",
            "Runtime",
            "Overview",
            "Genres",
        ],
        "+ Keywords": [
            "Identity",
            "Original language",
            "Release date",
            "Runtime",
            "Overview",
            "Genres",
            "Keywords",
        ],
        "+ Any certification": [
            "Identity",
            "Original language",
            "Release date",
            "Runtime",
            "Overview",
            "Genres",
            "Keywords",
            "Any certification",
        ],
    }

    print("\nCOMBINED METADATA COVERAGE")
    print("-" * 65)

    total = len(results)

    if not total:
        return

    for name, fields in scenarios.items():
        count = sum(
            all(result["coverage"][field] for field in fields) for result in results
        )

        print(f"{name:35} {count:4}/{total} ({count / total * 100:6.2f}%)")


def main():
    records = load_catalog()
    selected = select_sample(records)

    results = []
    failures = []

    print(f"\nStarted: {datetime.now(timezone.utc).isoformat()}")
    print(f"Selected movies: {len(selected)}")

    for index, (stratum, record) in enumerate(selected, 1):
        movie_id = record["id"]

        try:
            movie = get_movie(movie_id)

            results.append(
                {
                    "stratum": stratum,
                    "coverage": analyze_movie(movie),
                }
            )

        except requests.RequestException as error:
            failures.append(stratum)

            print(f"FAILED: ID {movie_id} — {error}")

        if index % 10 == 0 or index == len(selected):
            print(f"Progress: {index}/{len(selected)}")

        time.sleep(REQUEST_DELAY)

    print("\nEXPERIMENT SUMMARY")
    print("-" * 50)

    print(f"Selected movies: {len(selected)}")
    print(f"Successful requests: {len(results)}")
    print(f"Failed requests: {len(failures)}")

    for name, _, _ in STRATA:
        print(f"{name} failures: {failures.count(name)}")

    print_coverage(results)
    print_group_coverage(results)
    print_combined_coverage(results)


if __name__ == "__main__":
    main()
