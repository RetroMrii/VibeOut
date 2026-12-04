import json
from collections import Counter
from pathlib import Path


SAMPLE_DIR = Path(__file__).parent / "raw" / "tvmaze"


def load_latest_sample():
    files = sorted(SAMPLE_DIR.glob("sample_*.json"))

    if not files:
        raise FileNotFoundError("No TVmaze samples found")

    path = files[-1]

    print(f"Analyzing: {path.name}")

    with path.open(encoding="utf-8") as file:
        return json.load(file)["records"]


def is_present(value):
    if value is None:
        return False

    if isinstance(value, (str, list, dict)):
        return bool(value.strip() if isinstance(value, str) else value)

    return True


def has_duration(record):
    return any(
        isinstance(record.get(field), (int, float)) and record[field] > 0
        for field in ("averageRuntime", "runtime")
    )


def analyze_scenarios(records):
    scenarios = {
        "Identifiable series": lambda r: (
            is_present(r.get("id")) and is_present(r.get("name"))
        ),
        "Language metadata": lambda r: is_present(r.get("language")),
        "Language + release date": lambda r: (
            is_present(r.get("language")) and is_present(r.get("premiered"))
        ),
        "Language + release date + duration": lambda r: (
            is_present(r.get("language"))
            and is_present(r.get("premiered"))
            and has_duration(r)
        ),
        "Above + descriptive summary": lambda r: (
            is_present(r.get("language"))
            and is_present(r.get("premiered"))
            and has_duration(r)
            and is_present(r.get("summary"))
        ),
        "Above + genres": lambda r: (
            is_present(r.get("language"))
            and is_present(r.get("premiered"))
            and has_duration(r)
            and is_present(r.get("summary"))
            and is_present(r.get("genres"))
        ),
    }

    total = len(records)

    print("\nCOMBINED METADATA COVERAGE")
    print("-" * 80)

    for name, condition in scenarios.items():
        count = sum(condition(record) for record in records)

        print(f"{name:45} {count:5}/{total} ({count / total * 100:6.2f}%)")


def analyze_by_type(records):
    print("\nCOVERAGE BY CONTENT TYPE")
    print("-" * 80)

    types = Counter(record.get("type") for record in records)

    print(f"{'Type':20} {'Count':>7} {'Summary':>12} {'Genres':>12} {'Duration':>12}")

    for content_type, count in types.most_common():
        group = [record for record in records if record.get("type") == content_type]

        summaries = sum(is_present(r.get("summary")) for r in group)

        genres = sum(is_present(r.get("genres")) for r in group)

        durations = sum(has_duration(r) for r in group)

        print(
            f"{str(content_type):20} "
            f"{count:7} "
            f"{summaries / count * 100:11.2f}% "
            f"{genres / count * 100:11.2f}% "
            f"{durations / count * 100:11.2f}%"
        )


def analyze_adult_genre(records):
    print("\nADULT GENRE RECORDS")
    print("-" * 80)

    matches = [record for record in records if "Adult" in (record.get("genres") or [])]

    print(f"Flagged records: {len(matches)}")

    for record in matches:
        print(f"ID: {record['id']}")
        print(f"Title: {record['name']}")
        print(f"Type: {record['type']}")
        print(f"Genres: {record['genres']}")
        print()


def main():
    records = load_latest_sample()

    if not records:
        raise ValueError("Sample contains no records")

    analyze_scenarios(records)
    analyze_by_type(records)
    analyze_adult_genre(records)


if __name__ == "__main__":
    main()
