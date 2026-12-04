import argparse
import hashlib
import json
import os
import time

from collections import Counter, deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests


# ============================================================
# CONFIGURATION
# ============================================================

BASE_URL = "https://api.podcastindex.org/api/1.0"

API_KEY = os.getenv("PODCASTINDEX_API_KEY")
API_SECRET = os.getenv("PODCASTINDEX_API_SECRET")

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
    "hebrew": ["he", "iw"],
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

LANGUAGE_ALIASES = {
    "iw": "he",
    "heb": "he",
    "eng": "en",
    "ara": "ar",
    "fre": "fr",
    "fra": "fr",
    "ger": "de",
    "deu": "de",
    "spa": "es",
    "ita": "it",
    "jpn": "ja",
    "kor": "ko",
    "chi": "zh",
    "zho": "zh",
    "hin": "hi",
    "tur": "tr",
    "rus": "ru",
    "por": "pt",
    "per": "fa",
    "fas": "fa",
}

CATEGORIES = [
    "Arts",
    "Business",
    "Comedy",
    "Education",
    "Fiction",
    "Government",
    "History",
    "Health",
    "Kids",
    "Leisure",
    "Music",
    "News",
    "Religion",
    "Science",
    "Society",
    "Sports",
    "Technology",
    "True Crime",
    "TV",
]

SEARCH_TERMS = {
    "en": [
        "science",
        "history",
        "comedy",
        "technology",
        "psychology",
        "business",
        "music",
        "film",
        "gaming",
        "sports",
        "health",
        "fitness",
        "education",
        "philosophy",
        "culture",
        "travel",
        "stories",
        "news",
        "interviews",
        "books",
        "finance",
        "nature",
        "relationships",
        "society",
        "art",
        "politics",
        "food",
        "design",
        "space",
        "language",
        "learning",
        "conversation",
        "daily",
        "weekly",
        "fiction",
        "mystery",
        "crime",
        "meditation",
        "mindfulness",
        "personal development",
        "entrepreneur",
        "research",
        "literature",
        "life",
        "adventure",
        "world",
        "future",
        "podcast",
        "radio",
        "talk",
    ],
    "he": [
        "פודקאסט",
        "הסכת",
        "רדיו",
        "מדע",
        "היסטוריה",
        "טכנולוגיה",
        "קומדיה",
        "תרבות",
        "חברה",
        "כלכלה",
        "עסקים",
        "בריאות",
        "פסיכולוגיה",
        "ספורט",
        "מוזיקה",
        "ספרים",
        "קולנוע",
        "אמנות",
        "חינוך",
        "פילוסופיה",
        "פוליטיקה",
        "חדשות",
        "משפט",
        "משפחה",
        "הורות",
        "טיולים",
        "אוכל",
        "סיפורים",
        "ראיונות",
        "שיחות",
        "יזמות",
        "השקעות",
        "כסף",
        "יהדות",
        "תנך",
        "רוחניות",
        "עושים",
        "מדברים",
        "חושבים",
        "לומדים",
        "חיים",
        "אנשים",
        "ישראל",
        "עולם",
        "עתיד",
        "חלל",
        "טבע",
        "סביבה",
        "התפתחות",
        "מנהיגות",
        "קריירה",
        "שיווק",
        "דיגיטל",
        "מחשבים",
        "משחקים",
        "צחוק",
        "הומור",
        "אהבה",
        "זוגיות",
        "ילדים",
        "בינה מלאכותית",
        "רפואה",
        "שפה",
        "עברית",
        "מסע",
        "חיות כיס",
        "שיר אחד",
        "כאן",
        "גלי צהל",
        "רשת",
        "אקדמיה",
        "מחקר",
        "ידע",
    ],
    "ar": [
        "بودكاست",
        "إذاعة",
        "صوت",
        "علوم",
        "تاريخ",
        "تقنية",
        "تكنولوجيا",
        "ثقافة",
        "مجتمع",
        "اقتصاد",
        "أعمال",
        "صحة",
        "نفس",
        "رياضة",
        "موسيقى",
        "كتب",
        "سينما",
        "فن",
        "تعليم",
        "فلسفة",
        "سياسة",
        "أخبار",
        "قانون",
        "أسرة",
        "سفر",
        "طعام",
        "قصص",
        "حوارات",
        "مقابلات",
        "حديث",
        "مال",
        "استثمار",
        "تطوير",
        "حياة",
        "ناس",
        "عالم",
        "مستقبل",
        "فضاء",
        "طبيعة",
        "بيئة",
        "قيادة",
        "عمل",
        "تسويق",
        "ألعاب",
        "كوميديا",
        "ضحك",
        "حب",
        "علاقات",
        "أطفال",
        "ذكاء اصطناعي",
        "طب",
        "لغة",
        "عربي",
        "رحلة",
        "فنجان",
        "ثمانية",
        "أبجورة",
        "سوالف",
        "جلسة",
        "كلام",
        "حكايات",
        "معرفة",
        "بحث",
        "جامعة",
        "تجربة",
        "مصر",
        "لبنان",
        "السعودية",
        "الأردن",
        "المغرب",
        "العراق",
    ],
    "fr": [
        "podcast",
        "histoire",
        "science",
        "culture",
        "musique",
        "société",
        "technologie",
        "économie",
    ],
    "es": [
        "podcast",
        "historia",
        "ciencia",
        "cultura",
        "música",
        "sociedad",
        "tecnología",
        "economía",
    ],
    "de": [
        "Podcast",
        "Geschichte",
        "Wissenschaft",
        "Kultur",
        "Musik",
        "Gesellschaft",
        "Technologie",
        "Wirtschaft",
    ],
    "it": [
        "podcast",
        "storia",
        "scienza",
        "cultura",
        "musica",
        "società",
        "tecnologia",
        "economia",
    ],
    "ja": [
        "ポッドキャスト",
        "歴史",
        "科学",
        "文化",
        "音楽",
        "社会",
        "ニュース",
        "経済",
    ],
    "ko": [
        "팟캐스트",
        "역사",
        "과학",
        "문화",
        "음악",
        "사회",
        "뉴스",
        "경제",
    ],
    "zh": [
        "播客",
        "历史",
        "科学",
        "文化",
        "音乐",
        "社会",
        "科技",
        "经济",
    ],
    "hi": [
        "पॉडकास्ट",
        "इतिहास",
        "विज्ञान",
        "संस्कृति",
        "संगीत",
        "समाज",
        "समाचार",
        "कहानी",
    ],
    "tr": [
        "podcast",
        "tarih",
        "bilim",
        "kültür",
        "müzik",
        "toplum",
        "teknoloji",
        "ekonomi",
    ],
    "ru": [
        "подкаст",
        "история",
        "наука",
        "культура",
        "музыка",
        "общество",
        "технологии",
        "экономика",
    ],
    "pt": [
        "podcast",
        "história",
        "ciência",
        "cultura",
        "música",
        "sociedade",
        "tecnologia",
        "economia",
    ],
    "fa": [
        "پادکست",
        "تاریخ",
        "علم",
        "فرهنگ",
        "موسیقی",
        "جامعه",
        "فناوری",
        "اقتصاد",
    ],
}

REQUEST_DELAY = 0.5
MAX_RETRIES = 4

BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "raw" / "podcasts"
OUTPUT_DIR = BASE_DIR / "outputs" / "podcasts"

DATASET_PATH = RAW_DIR / "podcasts.jsonl"
REPORT_PATH = OUTPUT_DIR / "collection_report.json"

SESSION = requests.Session()


# ============================================================
# API CLIENT
# ============================================================


def create_headers():
    timestamp = str(int(time.time()))

    signature = hashlib.sha1(
        f"{API_KEY}{API_SECRET}{timestamp}".encode("utf-8")
    ).hexdigest()

    return {
        "User-Agent": "VibeOut-POC/0.1",
        "X-Auth-Key": API_KEY,
        "X-Auth-Date": timestamp,
        "Authorization": signature,
        "Accept": "application/json",
    }


def api_request(endpoint, params=None):
    url = f"{BASE_URL}/{endpoint}"

    last_error = None

    for attempt in range(MAX_RETRIES):
        try:
            response = SESSION.get(
                url,
                params=params,
                headers=create_headers(),
                timeout=60,
            )

            time.sleep(REQUEST_DELAY)

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "5")

                try:
                    wait = float(retry_after)
                except ValueError:
                    wait = 5

                last_error = RuntimeError("Podcast Index rate limit")

                print(f"Rate limited. Waiting {wait}s.")

                time.sleep(max(wait, 1))
                continue

            response.raise_for_status()

            try:
                payload = response.json()

            except ValueError as error:
                last_error = error

                print(
                    f"Invalid JSON from {endpoint} "
                    f"| HTTP {response.status_code} "
                    f"| {len(response.content)} bytes"
                )

                payload = None

            if payload is not None:
                if not isinstance(payload, dict):
                    raise ValueError("Unexpected API response type")

                if str(payload.get("status")).lower() == "false":
                    raise RuntimeError(
                        payload.get(
                            "description",
                            "Podcast Index API error",
                        )
                    )

                return payload

        except requests.HTTPError as error:
            last_error = error

            status = error.response.status_code if error.response is not None else None

            if status in (400, 401, 403, 404):
                raise

            print(f"HTTP failure: {status}")

        except requests.RequestException as error:
            last_error = error

            print(f"Network failure: {type(error).__name__}")

        if attempt < MAX_RETRIES - 1:
            time.sleep(2 ** (attempt + 1))

    raise RuntimeError(f"Retry limit exceeded: {endpoint}") from last_error


def get_feeds(payload):
    feeds = payload.get("feeds") or []

    if not isinstance(feeds, list):
        raise ValueError("Unexpected feeds response structure")

    return [feed for feed in feeds if isinstance(feed, dict)]


def discover_trending(language, category=None):
    params = {
        "lang": language,
        "max": 100,
    }

    if category:
        params["cat"] = category

    return get_feeds(
        api_request(
            "podcasts/trending",
            params,
        )
    )


def discover_recent(language, category=None):
    params = {
        "lang": language,
        "max": 1000,
    }

    if category:
        params["cat"] = category

    return get_feeds(
        api_request(
            "recent/feeds",
            params,
        )
    )


def search_podcasts(term):
    return get_feeds(
        api_request(
            "search/byterm",
            {
                "q": term,
                "max": 100,
                "fulltext": "",
            },
        )
    )


# ============================================================
# LANGUAGE NORMALIZATION
# ============================================================


def normalize_language(value):
    if not isinstance(value, str):
        return None

    value = value.strip().lower()

    if not value:
        return None

    value = value.replace("_", "-")
    base_language = value.split("-")[0]

    if base_language in {"unknown", "und", "mul", "zxx"}:
        return None

    return LANGUAGE_ALIASES.get(
        base_language,
        base_language,
    )


def language_group(value):
    language = normalize_language(value)

    if language == "en":
        return "english"

    if language == "he":
        return "hebrew"

    if language == "ar":
        return "arabic"

    if language in LANGUAGE_GROUPS["other"]:
        return "other"

    return None


# ============================================================
# IDENTITY AND VALIDATION
# ============================================================


def normalize_url(value):
    if not isinstance(value, str):
        return None

    value = value.strip()

    if not value:
        return None

    try:
        parts = urlsplit(value)
    except ValueError:
        return None

    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return None

    return urlunsplit(
        (
            parts.scheme.lower(),
            parts.netloc.lower(),
            parts.path,
            parts.query,
            "",
        )
    )


def normalize_guid(value):
    if not isinstance(value, str):
        return None

    return value.strip().lower() or None


def positive_integer(value):
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value

    return None


def normalize_explicit(value):
    if isinstance(value, bool):
        return value

    if isinstance(value, int):
        if value in (0, 1):
            return bool(value)

    if isinstance(value, str):
        value = value.strip().lower()

        if value in {"true", "yes", "1", "explicit"}:
            return True

        if value in {"false", "no", "0", "clean"}:
            return False

    return None


def rejection_reason(feed, group):
    if not positive_integer(feed.get("id")):
        return "missing_or_invalid_id"

    if not (feed.get("title") or "").strip():
        return "missing_title"

    if not normalize_url(feed.get("url")):
        return "missing_or_invalid_feed_url"

    if language_group(feed.get("language")) != group:
        return "language_mismatch"

    if not (feed.get("description") or "").strip():
        return "missing_description"

    medium = (feed.get("medium") or "").strip().lower()

    if medium and medium not in {
        "podcast",
        "video",
        "mixed",
    }:
        return "non_podcast_medium"

    episode_count = feed.get("episodeCount")

    if episode_count == 0:
        return "zero_indexed_episodes"

    if feed.get("dead") in (1, True, "1"):
        return "dead_feed"

    return None


# ============================================================
# NORMALIZATION
# ============================================================


def normalize_categories(value):
    if isinstance(value, dict):
        return sorted(
            {str(category).strip() for category in value.values() if category}
        )

    if isinstance(value, list):
        return sorted(
            {
                category.strip()
                for category in value
                if isinstance(category, str) and category.strip()
            }
        )

    return []


def normalize_podcast(feed, group, discovery):
    return {
        "id": f"podcastindex_{feed['id']}",
        "source": "Podcast Index",
        "source_id": feed["id"],
        "media_type": "podcast_show",
        "language_group": group,
        "title": feed.get("title"),
        "author": feed.get("author") or None,
        "owner_name": (feed.get("ownerName") or None),
        "description": (feed.get("description") or None),
        "original_language": normalize_language(feed.get("language")),
        "source_language": feed.get("language"),
        "genres": normalize_categories(feed.get("categories")),
        "source_categories": (feed.get("categories") or {}),
        "number_of_episodes": positive_integer(feed.get("episodeCount")),
        "explicit": normalize_explicit(feed.get("explicit")),
        "medium": feed.get("medium") or None,
        "feed_url": normalize_url(feed.get("url")),
        "original_feed_url": normalize_url(feed.get("originalUrl")),
        "website": feed.get("link") or None,
        "image_url": feed.get("image") or None,
        "artwork_url": feed.get("artwork") or None,
        "podcast_guid": normalize_guid(feed.get("podcastGuid")),
        "external_ids": {
            key: value
            for key, value in {
                "itunes_id": positive_integer(feed.get("itunesId")),
                "podcast_guid": normalize_guid(feed.get("podcastGuid")),
            }.items()
            if value is not None
        },
        "last_update_timestamp": positive_integer(feed.get("lastUpdateTime")),
        "last_crawl_timestamp": positive_integer(feed.get("lastCrawlTime")),
        "last_parse_timestamp": positive_integer(feed.get("lastParseTime")),
        "newest_item_timestamp": positive_integer(feed.get("newestItemPubdate")),
        # These require episode-level enrichment.
        "release_date": None,
        "duration_minutes": None,
        "duration_source": None,
        "discovery": discovery,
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
                    f"Invalid JSONL at line "
                    f"{line_number}. "
                    "Repair dataset before resuming."
                ) from error

            records[record["source_id"]] = record

    print(f"Loaded {len(records)} existing podcasts.")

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
# DISCOVERY STRATEGIES
# ============================================================


def build_discovery_tasks(group):
    languages = LANGUAGE_GROUPS[group]

    tasks = deque()

    # Initial broad discovery.

    for language in languages:
        tasks.append(
            {
                "strategy": "trending",
                "language": language,
                "category": None,
            }
        )

        tasks.append(
            {
                "strategy": "recent",
                "language": language,
                "category": None,
            }
        )

    # Diversify by podcast category.

    for category in CATEGORIES:
        for language in languages:
            tasks.append(
                {
                    "strategy": "trending",
                    "language": language,
                    "category": category,
                }
            )

            tasks.append(
                {
                    "strategy": "recent",
                    "language": language,
                    "category": category,
                }
            )

    # Native-language keyword discovery.
    # Hebrew and legacy Hebrew share search terms.

    search_languages = [language for language in languages if language != "iw"]

    maximum_terms = max(
        (len(SEARCH_TERMS.get(language, [])) for language in search_languages),
        default=0,
    )

    for index in range(maximum_terms):
        for language in search_languages:
            terms = SEARCH_TERMS.get(language, [])

            if index >= len(terms):
                continue

            tasks.append(
                {
                    "strategy": "keyword",
                    "language": language,
                    "term": terms[index],
                }
            )

    return tasks


def execute_discovery(task):
    strategy = task["strategy"]

    if strategy == "trending":
        return discover_trending(
            task["language"],
            task.get("category"),
        )

    if strategy == "recent":
        return discover_recent(
            task["language"],
            task.get("category"),
        )

    if strategy == "keyword":
        return search_podcasts(task["term"])

    raise ValueError(f"Unknown discovery strategy: {strategy}")


def candidate_stream(
    group,
    max_queries,
    statistics,
):
    tasks = build_discovery_tasks(group)

    requests_made = 0
    consecutive_failures = 0

    # Keep multiple discovery streams active so
    # one large response cannot dominate acquisition.

    active = deque()
    active_limit = 12

    while active or (tasks and requests_made < max_queries):
        while len(active) < active_limit and tasks and requests_made < max_queries:
            task = tasks.popleft()

            requests_made += 1

            statistics["discovery_requests"] += 1

            try:
                feeds = execute_discovery(task)

                consecutive_failures = 0

            except requests.HTTPError as error:
                status = (
                    error.response.status_code if error.response is not None else None
                )

                if status in (401, 403):
                    raise

                consecutive_failures += 1

                statistics["discovery_failures"] += 1

                print(f"Discovery failed: {task} | HTTP {status}")

                if consecutive_failures >= 5:
                    raise RuntimeError(
                        "Five consecutive discovery failures. Check API access."
                    )

                continue

            except (
                requests.RequestException,
                RuntimeError,
                ValueError,
            ) as error:
                consecutive_failures += 1

                statistics["discovery_failures"] += 1

                print(f"Discovery failed: {task} | {error}")

                if consecutive_failures >= 5:
                    raise RuntimeError(
                        "Five consecutive discovery failures. Check API access."
                    ) from error

                continue

            statistics["returned_candidates"] += len(feeds)

            print(
                f"\nDiscovery: "
                f"{task['strategy']} | "
                f"{task['language']} | "
                f"{task.get('category') or task.get('term') or 'all'} "
                f"| {len(feeds)} returned"
            )

            if feeds:
                active.append(
                    {
                        "task": task,
                        "buffer": deque(feeds),
                    }
                )

        if not active:
            break

        stream = active.popleft()

        feed = stream["buffer"].popleft()

        if stream["buffer"]:
            active.append(stream)

        yield feed, stream["task"]


# ============================================================
# COLLECTION
# ============================================================


def collect_group(
    group,
    target,
    records,
    max_queries,
    persist,
    rejected,
    statistics,
):
    collected_count = sum(
        record["language_group"] == group for record in records.values()
    )

    seen_ids = set(records)

    seen_guids = {
        record["podcast_guid"]
        for record in records.values()
        if record.get("podcast_guid")
    }

    seen_urls = {
        url
        for record in records.values()
        for url in (
            record.get("feed_url"),
            record.get("original_feed_url"),
        )
        if url
    }

    print(f"\n{'=' * 65}")
    print(f"{group.upper()} - target: {target}")
    print("=" * 65)

    print(f"Already collected: {collected_count}")

    if collected_count >= target:
        print("Target already reached.")
        return

    started = time.monotonic()

    for feed, discovery in candidate_stream(
        group,
        max_queries,
        statistics,
    ):
        feed_id = feed.get("id")

        if feed_id in seen_ids:
            statistics["duplicate_ids"] += 1
            continue

        reason = rejection_reason(feed, group)

        if reason:
            rejected[reason] += 1
            continue

        record = normalize_podcast(
            feed,
            group,
            discovery,
        )

        guid = record.get("podcast_guid")

        urls = {
            url
            for url in (
                record.get("feed_url"),
                record.get("original_feed_url"),
            )
            if url
        }

        if guid and guid in seen_guids:
            statistics["duplicate_guids"] += 1
            continue

        if urls.intersection(seen_urls):
            statistics["duplicate_urls"] += 1
            continue

        if persist:
            save_record(record)

        records[feed_id] = record

        seen_ids.add(feed_id)

        if guid:
            seen_guids.add(guid)

        seen_urls.update(urls)

        collected_count += 1

        print(
            f"[{collected_count}/{target}] "
            f"{record['title']} | "
            f"{record['original_language']} | "
            f"{record['number_of_episodes']} episodes"
        )

        if collected_count >= target:
            break

    elapsed = time.monotonic() - started

    print(f"\nCollected: {collected_count}/{target}")
    print(f"Elapsed: {elapsed / 60:.2f} minutes")

    if collected_count < target:
        print(f"WARNING: Target shortfall of {target - collected_count} podcasts.")

    print("\nDISCOVERY STATISTICS")

    for field, count in statistics.items():
        print(f"{field:30} {count}")

    if rejected:
        print("\nREJECTED CANDIDATE OCCURRENCES")

        for reason, count in rejected.most_common():
            print(f"  {reason}: {count}")


# ============================================================
# COVERAGE ANALYSIS
# ============================================================


def is_present(value):
    if value is None:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    if isinstance(value, (list, dict)):
        return bool(value)

    return True


def calculate_coverage(records):
    fields = [
        "title",
        "author",
        "description",
        "original_language",
        "genres",
        "number_of_episodes",
        "explicit",
        "feed_url",
        "website",
        "podcast_guid",
        "itunes_id",
        "last_update_timestamp",
        "last_crawl_timestamp",
        "newest_item_timestamp",
        "release_date",
        "duration_minutes",
    ]

    total = len(records)
    coverage = {}

    for field in fields:
        present = 0

        for record in records:
            if field == "itunes_id":
                value = record.get("external_ids", {}).get("itunes_id")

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
        print("No podcasts collected.")
        return

    print("\nMETADATA COVERAGE")
    print("-" * 70)

    for field, result in calculate_coverage(records).items():
        print(
            f"{field:28} "
            f"{result['present']:5}/"
            f"{result['total']:<5} "
            f"{result['percentage']:7.2f}%"
        )


def episode_distribution(records):
    bins = {
        "unknown": 0,
        "1-9": 0,
        "10-49": 0,
        "50-99": 0,
        "100-499": 0,
        "500+": 0,
    }

    for record in records:
        value = record.get("number_of_episodes")

        if not positive_integer(value):
            bins["unknown"] += 1

        elif value < 10:
            bins["1-9"] += 1

        elif value < 50:
            bins["10-49"] += 1

        elif value < 100:
            bins["50-99"] += 1

        elif value < 500:
            bins["100-499"] += 1

        else:
            bins["500+"] += 1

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

    languages = Counter(record["original_language"] for record in records)

    raw_languages = Counter(
        record.get("source_language") or "Unknown" for record in records
    )

    genres = Counter(
        genre for record in records for genre in set(record.get("genres", []))
    )

    authors = Counter(record["author"] for record in records if record.get("author"))

    explicit_counts = Counter(
        "unknown"
        if record.get("explicit") is None
        else "explicit"
        if record["explicit"] is True
        else "non_explicit"
        for record in records
    )

    media_types = Counter(record.get("medium") or "unknown" for record in records)

    discovery_sources = Counter(
        record.get("discovery", {}).get("strategy", "unknown") for record in records
    )

    episodes = episode_distribution(records)

    unique_guids = {
        record["podcast_guid"] for record in records if record.get("podcast_guid")
    }

    unique_feed_urls = {
        record["feed_url"] for record in records if record.get("feed_url")
    }

    target_total = sum(targets.values())

    print(f"\n{'=' * 65}")
    print("OVERALL COLLECTION SUMMARY")
    print("=" * 65)

    print(f"Target: {target_total}")
    print(f"Collected: {len(records)}")

    print(f"Unique IDs: {len({r['id'] for r in records})}")

    print(f"Unique GUIDs: {len(unique_guids)}")

    print(f"Unique feed URLs: {len(unique_feed_urls)}")

    print(f"Unique author strings: {len(authors)}")

    group_report = {}

    print("\nLANGUAGE GROUPS")

    for group, target in targets.items():
        collected = groups[group]

        group_report[group] = {
            "target": target,
            "collected": collected,
            "shortfall": max(target - collected, 0),
            "completion_percentage": round(collected / target * 100, 2),
        }

        print(f"{group:15} {collected:5}/{target:<5} {collected / target * 100:7.2f}%")

    print("\nNORMALIZED LANGUAGES")

    for language, count in languages.most_common():
        print(f"{language:15} {count}")

    print("\nSOURCE LANGUAGE VALUES")

    for language, count in raw_languages.most_common():
        print(f"{language:15} {count}")

    print("\nEPISODE COUNT DISTRIBUTION")

    for label, count in episodes.items():
        print(f"{label:15} {count}")

    print("\nEXPLICIT CONTENT FLAGS")

    for label, count in explicit_counts.items():
        print(f"{label:20} {count}")

    print("\nFEED MEDIUM")

    for label, count in media_types.most_common():
        print(f"{label:20} {count}")

    print("\nTOP CATEGORIES")

    for genre, count in genres.most_common(20):
        print(f"{genre:25} {count}")

    print("\nTOP AUTHOR STRINGS")

    for author, count in authors.most_common(10):
        print(f"{author:35} {count}")

    print("\nDISCOVERY SOURCES")

    for label, count in discovery_sources.most_common():
        print(f"{label:20} {count}")

    print("\nDISCOVERY STATISTICS - CURRENT RUN")

    for group, statistics in discovery_statistics.items():
        print(f"\n{group.upper()}")

        for field, count in statistics.items():
            print(f"  {field:30} {count}")

    print("\nREJECTIONS - CURRENT RUN")

    for group, reasons in rejected.items():
        print(f"\n{group.upper()}")

        for reason, count in reasons.most_common():
            print(f"  {reason}: {count}")

    report_coverage(records)

    report = {
        "source": "Podcast Index",
        "media_type": "podcast_show",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target_total": target_total,
        "collected_total": len(records),
        "unique_ids": len({record["id"] for record in records}),
        "unique_guids": len(unique_guids),
        "unique_feed_urls": len(unique_feed_urls),
        "unique_author_strings": len(authors),
        "language_groups": group_report,
        "normalized_languages": dict(languages),
        "source_languages": dict(raw_languages),
        "episode_count_distribution": episodes,
        "explicit_flags": dict(explicit_counts),
        "feed_medium": dict(media_types),
        "genres": dict(genres),
        "authors": dict(authors),
        "discovery_sources": dict(discovery_sources),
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
    parser = argparse.ArgumentParser(description="VibeOut Podcast Index acquisition")

    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Collect only 20 podcast shows",
    )

    parser.add_argument(
        "--persist",
        action="store_true",
        help="Save and resume the JSONL dataset",
    )

    parser.add_argument(
        "--max-queries",
        type=int,
        default=1000,
        help="Maximum discovery requests per group",
    )

    args = parser.parse_args()

    if args.max_queries < 1:
        parser.error("--max-queries must be positive")

    if not API_KEY or not API_SECRET:
        raise RuntimeError("Podcast Index credentials are missing")

    targets = SMOKE_TARGETS if args.smoke else TARGETS

    records = load_existing_records() if args.persist else {}

    rejected = {group: Counter() for group in targets}

    discovery_statistics = {group: Counter() for group in targets}

    print("=" * 65)
    print("VIBEOUT - PODCAST ACQUISITION")
    print("=" * 65)

    print(f"Target: {sum(targets.values())} shows")

    print(f"Maximum discovery requests per group: {args.max_queries}")

    print(f"Persistent storage: {args.persist}")

    started = time.monotonic()

    completed = False

    try:
        for group, target in targets.items():
            collect_group(
                group=group,
                target=target,
                records=records,
                max_queries=args.max_queries,
                persist=args.persist,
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
            print("\nALL COLLECTION TARGETS REACHED.")

        else:
            print("\nCOLLECTION FINISHED WITH SHORTFALLS.")


if __name__ == "__main__":
    main()
