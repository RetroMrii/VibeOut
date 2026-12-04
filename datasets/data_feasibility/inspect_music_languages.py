import time

from inspect_music import SESSION, MB_URL


LANGUAGES = {
    "English": ["eng"],
    "Hebrew": ["heb"],
    "Arabic (generic)": ["ara"],
    "Arabic (selected varieties)": [
        "ara",
        "arb",
        "arz",
        "apc",
        "ajp",
        "ary",
        "acm",
        "aeb",
        "afb",
        "ayl",
        "acw",
        "acx",
    ],
}


def count_works(query):
    response = SESSION.get(
        f"{MB_URL}/work",
        params={
            "query": query,
            "fmt": "json",
            "limit": 1,
        },
        timeout=30,
    )

    response.raise_for_status()

    return response.json()["count"]


def main():
    for name, codes in LANGUAGES.items():
        language_query = "(" + " OR ".join(f"lang:{code}" for code in codes) + ")"

        queries = {
            "All language-tagged works": language_query,
            "Songs": f"{language_query} AND type:song",
            "Songs with linked recordings": f"{language_query} AND type:song "
            "AND recording_count:[1 TO *]",
        }

        print(f"\n{name.upper()}")
        print("-" * 60)

        for label, query in queries.items():
            try:
                count = count_works(query)
                print(f"{label:35} {count:>10,}")

            except Exception as error:
                print(f"{label}: FAILED - {error}")

            time.sleep(2)


if __name__ == "__main__":
    main()
