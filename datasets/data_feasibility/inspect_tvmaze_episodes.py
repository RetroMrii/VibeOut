import random
import time
from collections import defaultdict
from datetime import datetime, timezone
from statistics import mean

import requests

from sample_tvmaze import create_session, BASE_URL
from analyze_tvmaze import load_latest_sample


SAMPLE_SIZE = 30
RANDOM_SEED = 42


def select_sample(records):
    rng = random.Random(RANDOM_SEED)
    groups = defaultdict(list)

    for record in records:
        groups[record["type"]].append(record)

    for group in groups.values():
        rng.shuffle(group)

    selected = []

    while len(selected) < SAMPLE_SIZE:
        added = False

        for content_type in sorted(groups):
            if groups[content_type]:
                selected.append(groups[content_type].pop())
                added = True

            if len(selected) >= SAMPLE_SIZE:
                break

        if not added:
            break

    return selected


def fetch_episodes(session, show_id):
    response = session.get(
        f"{BASE_URL}/shows/{show_id}/episodes",
        timeout=30,
    )

    response.raise_for_status()

    episodes = response.json()

    if not isinstance(episodes, list):
        raise ValueError("Expected episode list")

    return episodes


def analyze_episodes(show, episodes):
    runtimes = [
        episode["runtime"]
        for episode in episodes
        if isinstance(episode.get("runtime"), (int, float)) and episode["runtime"] > 0
    ]

    seasons = {
        episode["season"] for episode in episodes if episode.get("season") is not None
    }

    episode_count = len(episodes)
    known_runtimes = len(runtimes)

    complete = episode_count > 0 and known_runtimes == episode_count

    return {
        "id": show["id"],
        "title": show["name"],
        "type": show["type"],
        "status": show["status"],
        "episodes": episode_count,
        "seasons": len(seasons),
        "known_runtimes": known_runtimes,
        "missing_runtimes": episode_count - known_runtimes,
        "runtime_complete": complete,
        "known_runtime_minutes": sum(runtimes),
        "mean_runtime": mean(runtimes) if runtimes else None,
        "total_runtime_minutes": sum(runtimes) if complete else None,
    }


def print_result(result):
    total_minutes = result["total_runtime_minutes"]

    total = f"{total_minutes / 60:.1f}h" if total_minutes is not None else "Unknown"

    print(
        f"{result['title'][:35]:35} "
        f"{result['episodes']:5} "
        f"{result['seasons']:5} "
        f"{result['missing_runtimes']:8} "
        f"{total:>12}"
    )


def main():
    records = load_latest_sample()
    selected = select_sample(records)

    results = []
    failures = []

    print(f"\nRetrieved at: {datetime.now(timezone.utc).isoformat()}")
    print(f"Selected series: {len(selected)}\n")

    print(f"{'Title':35} {'Eps':>5} {'Seas':>5} {'Missing':>8} {'Total':>12}")

    print("-" * 75)

    with create_session() as session:
        for show in selected:
            try:
                episodes = fetch_episodes(session, show["id"])
                result = analyze_episodes(show, episodes)

                results.append(result)
                print_result(result)

            except (requests.RequestException, ValueError) as error:
                failures.append(show["id"])
                print(f"FAILED: {show['name']} — {error}")

            time.sleep(1)

    complete = sum(result["runtime_complete"] for result in results)

    total_episodes = sum(result["episodes"] for result in results)

    missing_runtimes = sum(result["missing_runtimes"] for result in results)

    print("\nEXPERIMENT SUMMARY")
    print("-" * 50)

    print(f"Selected series: {len(selected)}")
    print(f"Successful requests: {len(results)}")
    print(f"Failed requests: {len(failures)}")
    print(f"Total recorded episodes: {total_episodes}")
    print(f"Missing episode runtimes: {missing_runtimes}")
    print(f"Complete runtime series: {complete}")

    if results:
        print(f"Series runtime completeness: {complete / len(results) * 100:.2f}%")

    if total_episodes:
        print(
            f"Episode runtime coverage: "
            f"{(total_episodes - missing_runtimes) / total_episodes * 100:.2f}%"
        )


if __name__ == "__main__":
    main()
