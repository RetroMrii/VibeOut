import gzip
import json
import time

from collections import defaultdict

import requests

from inspect_tmdb_tv import get_tv_export, get_tv_show

from sample_tmdb import (
    STRATA,
    REQUEST_DELAY,
    select_sample,
    has_text,
    print_coverage,
    print_group_coverage,
    print_combined_coverage,
)


def load_catalog():
    filename, compressed = get_tv_export()

    records = [
        json.loads(line)
        for line in gzip.decompress(compressed).splitlines()
        if line.strip()
    ]

    print(f"Loaded export: {filename}")

    return records


def extract_certifications(show):
    certifications = defaultdict(set)

    for entry in show.get("content_ratings", {}).get("results", []):
        country = entry.get("iso_3166_1")
        rating = entry.get("rating")

        if country and has_text(rating):
            certifications[country].add(rating)

    return certifications


def positive_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def analyze_show(show):
    certifications = extract_certifications(show)

    external_ids = show.get("external_ids") or {}

    keywords = show.get("keywords", {}).get("results", [])

    runtimes = show.get("episode_run_time") or []

    return {
        "Identity": (show.get("id") is not None and has_text(show.get("name"))),
        "Original language": has_text(show.get("original_language")),
        "Spoken languages": bool(show.get("spoken_languages")),
        "Release date": has_text(show.get("first_air_date")),
        "Runtime": any(positive_number(runtime) for runtime in runtimes),
        "Episode count": positive_number(show.get("number_of_episodes")),
        "Season count": positive_number(show.get("number_of_seasons")),
        "Genres": bool(show.get("genres")),
        "Overview": has_text(show.get("overview")),
        "Keywords": bool(keywords),
        "Any certification": bool(certifications),
        "US certification": bool(certifications.get("US")),
        "GB certification": bool(certifications.get("GB")),
        "IL certification": bool(certifications.get("IL")),
        "Audience rating": (
            (show.get("vote_count") or 0) > 0 and show.get("vote_average") is not None
        ),
        "IMDb ID": has_text(external_ids.get("imdb_id")),
        "TVDB ID": positive_number(external_ids.get("tvdb_id")),
        "Wikidata ID": has_text(external_ids.get("wikidata_id")),
        "Adult flag": isinstance(show.get("adult"), bool),
    }


def print_enrichment_coverage(results):
    total = len(results)

    if not total:
        return

    missing_runtime = [
        result for result in results if not result["coverage"]["Runtime"]
    ]

    linkable = [
        result
        for result in missing_runtime
        if (result["coverage"]["IMDb ID"] or result["coverage"]["TVDB ID"])
    ]

    missing_certification = [
        result for result in results if not result["coverage"]["Any certification"]
    ]

    print("\nENRICHMENT POTENTIAL")
    print("-" * 60)

    print(f"Missing runtime: {len(missing_runtime)}")
    print(f"Missing runtime with external ID: {len(linkable)}")

    if missing_runtime:
        print(
            "Potentially linkable missing-runtime records: "
            f"{len(linkable) / len(missing_runtime) * 100:.2f}%"
        )

    print(f"Missing any certification: {len(missing_certification)}")


def main():
    records = load_catalog()
    selected = select_sample(records)

    results = []
    failures = []

    adult_flags = {
        "True": 0,
        "False": 0,
        "Missing": 0,
    }

    for index, (stratum, record) in enumerate(selected, 1):
        show_id = record["id"]

        try:
            show = get_tv_show(show_id)

            adult = show.get("adult")

            if isinstance(adult, bool):
                adult_flags[str(adult)] += 1
            else:
                adult_flags["Missing"] += 1

            results.append(
                {
                    "stratum": stratum,
                    "coverage": analyze_show(show),
                }
            )

        except requests.RequestException as error:
            failures.append(stratum)

            print(f"FAILED: ID {show_id} - {error}")

        if index % 10 == 0 or index == len(selected):
            print(f"Progress: {index}/{len(selected)}")

        time.sleep(REQUEST_DELAY)

    print("\nEXPERIMENT SUMMARY")
    print("-" * 50)

    print(f"Selected series: {len(selected)}")
    print(f"Successful requests: {len(results)}")
    print(f"Failed requests: {len(failures)}")

    for name, _, _ in STRATA:
        print(f"{name} failures: {failures.count(name)}")

    print("\nADULT CLASSIFICATION")

    for flag, count in adult_flags.items():
        print(f"{flag}: {count}")

    print_coverage(results)
    print_group_coverage(results)
    print_combined_coverage(results)
    print_enrichment_coverage(results)


if __name__ == "__main__":
    main()
