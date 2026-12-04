import json
import os

import requests


BASE_URL = "https://api.themoviedb.org/3"

ACCESS_TOKEN = os.getenv("TMDB_ACCESS_TOKEN")

if not ACCESS_TOKEN:
    raise RuntimeError("TMDB_ACCESS_TOKEN is not configured")

HEADERS = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Accept": "application/json",
}


def get_movie(movie_id):
    response = requests.get(
        f"{BASE_URL}/movie/{movie_id}",
        headers=HEADERS,
        params={
            "language": "en-US",
            "append_to_response": "release_dates,keywords,external_ids",
        },
        timeout=30,
    )

    response.raise_for_status()

    return response.json()


def main():
    movie = get_movie(157336)

    certifications = {}

    for country in movie.get("release_dates", {}).get("results", []):
        ratings = {
            entry["certification"]
            for entry in country.get("release_dates", [])
            if entry.get("certification")
        }

        if ratings:
            certifications[country["iso_3166_1"]] = sorted(ratings)

    summary = {
        "id": movie.get("id"),
        "title": movie.get("title"),
        "original_title": movie.get("original_title"),
        "original_language": movie.get("original_language"),
        "spoken_languages": [
            lang["english_name"] for lang in movie.get("spoken_languages", [])
        ],
        "release_date": movie.get("release_date"),
        "runtime": movie.get("runtime"),
        "genres": [genre["name"] for genre in movie.get("genres", [])],
        "overview": movie.get("overview"),
        "adult": movie.get("adult"),
        "popularity": movie.get("popularity"),
        "vote_average": movie.get("vote_average"),
        "vote_count": movie.get("vote_count"),
        "keywords": [
            keyword["name"] for keyword in movie.get("keywords", {}).get("keywords", [])
        ],
        "certifications": {
            country: certifications.get(country) for country in ("US", "GB", "IL")
        },
        "total_certification_countries": len(certifications),
        "external_ids": movie.get("external_ids"),
    }

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
