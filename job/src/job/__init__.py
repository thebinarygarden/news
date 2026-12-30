"""News, the daily news briefing.

`job [--local] [--day YYYY-MM-DD]`

A run has four steps, and `files.py` describes what they write:

1. Collect every topic's articles, from its feeds and from public data (`data.py`),
   and save all of them.
2. Plan the day in one call that reads every article: the day's stories, each
   once, with every topic it belongs to, all its articles from any topic, the
   earlier story it continues (`threads.py`) and whether it is a top story.
3. Write each planned story, one call each, in English and Spanish at once.
4. Observe: from the written stories and their articles, an observation for
   each topic and notes on single stories.

A file already saved for today is loaded instead of being made again, so a
second run in a day costs nothing. A file that records an error is the
exception: it is made again, and a run that leaves one behind exits with an
error so that the job is retried.

`--local` is for trying out prompt changes: it reads and writes the same files
under `out/`, never the bucket, always makes the day's files again, and saves
what the run made and cost to `out/<date>/run.json`.

`--day` remakes a past day from the articles saved for it, without reading the
feeds. Days build on the day before, so rebuild several oldest first.
"""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date, datetime, timedelta
from functools import partial
from zoneinfo import ZoneInfo

from job import claude, store
from job.data import fetch_data
from job.fetch import Article, fetch_topic
from job.files import Day, Stories, Story
from job.observe import observe
from job.plan import Planned, plan
from job.threads import Read, open_threads
from job.topics import LANGUAGES, TOPICS, Language, Topic
from job.write import Written, write_story

News = dict[Language, Stories]


def collect(today: date, topic: Topic, read: Read, local: bool, replay: bool) -> list[Article]:
    """The topic's articles for the day, all of them saved, cited in a story or not.

    An article that yesterday's stories cited is left out, so a late or
    re-dated article is not reported twice. Stories point at articles by id, so
    an article already in today's file is kept: a later run that no longer sees
    it must not break a saved story. A replay reads the saved file instead of
    the feeds, and changes nothing in it.
    """
    yesterday = read(f"{today - timedelta(days=1)}/en/stories.json")
    reported = {
        article_id
        for story in (Stories.model_validate_json(yesterday).stories if yesterday else [])
        for article_id in story.article_ids
    }
    file = f"{today}/articles/{topic}.json"
    if replay:
        saved = json.loads(read(file) or "[]")
        fields = ("title", "description", "url", "publisher")
        found = [
            Article(
                **{name: row[name] for name in fields},
                published=datetime.fromisoformat(row["published"]),
            )
            for row in saved
        ]
        return [article for article in found if article.id not in reported]
    found = fetch_topic(topic) + fetch_data(topic)
    articles = [article for article in found if article.id not in reported]
    earlier = None if local else read(file)
    rows = {row["id"]: row for row in json.loads(earlier)} if earlier else {}
    for article in articles:
        rows[article.id] = {**asdict(article), "published": article.published.isoformat()}
    store.write(file, json.dumps(list(rows.values()), indent=2, ensure_ascii=False), local)
    return articles


def write_all(
    day: str, planned: list[Planned], articles: dict[str, Article], read: Read
) -> dict[Language, list[Story]]:
    """Every planned story, written in parallel and numbered in the plan's order.

    A story whose call fails is tried once more. If it fails again it is left
    out and logged, rather than costing the whole day.
    """

    def write(index: int, story: Planned) -> Written | None:
        for attempt in (1, 2):
            try:
                return write_story(story, articles, read, label=f"story {index}")
            except Exception as error:
                print(f'[news] story {index} ("{story.label}"), try {attempt}: {error!r}')
        return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        written = list(pool.map(write, range(1, len(planned) + 1), planned))
    kept = [(story, text) for story, text in zip(planned, written, strict=True) if text]
    stories: dict[Language, list[Story]] = {language: [] for language in LANGUAGES}
    for number, (story, text) in enumerate(kept, start=1):
        before = story.continues
        for language in LANGUAGES:
            stories[language].append(
                Story(
                    headline=getattr(text, language).headline,
                    summary=getattr(text, language).summary,
                    topics=story.topics,
                    top=story.top,
                    article_ids=story.article_ids,
                    thread=before.thread if before else f"{day}/{number}",
                    previous=before.name if before else None,
                )
            )
    return stories


def todays_news(today: date, local: bool, replay: bool) -> tuple[News, int]:
    """Today's stories, loaded if saved and made if not, and how many articles
    the plan read."""
    day = today.isoformat()
    read = partial(store.read, local=local)
    files = {language: f"{day}/{language}/stories.json" for language in LANGUAGES}

    if not (local or replay):
        found = {language: read(file) for language, file in files.items()}
        saved = {
            language: Stories.model_validate_json(text) for language, text in found.items() if text
        }
        if len(saved) == len(LANGUAGES) and all(s.reason != "error" for s in saved.values()):
            print("[news] stories: already saved, not made again")
            return saved, 0

    stories, reason, by_id = None, None, {}
    try:
        with ThreadPoolExecutor(max_workers=len(TOPICS)) as pool:
            collected = list(
                pool.map(lambda topic: collect(today, topic, read, local, replay), TOPICS)
            )
        by_id = {article.id: article for found in collected for article in found}
        if not by_id:
            reason = "no_articles"
        else:
            articles = dict(zip(TOPICS, collected, strict=True))
            planned = plan(articles, open_threads(today, read))
            stories = write_all(day, planned, by_id, read)
            if not stories["en"]:
                reason = "no_stories"
    except Exception as error:
        print(f"[news] stories: failed: {error!r}")
        reason = "error"
    news: News = {}
    cost = round(sum(usage.cost for usage in claude.spent), 4)
    for language, file in files.items():
        if reason:
            news[language] = Stories(status="skipped", reason=reason, cost=cost)
        else:
            news[language] = Stories(status="published", stories=stories[language], cost=cost)
        store.write(file, news[language].model_dump_json(indent=2), local)
    english = news["en"].stories
    counts = (
        f"{len(english)} stories, {sum(story.top for story in english)} top, "
        f"{sum(bool(story.previous) for story in english)} continuing, "
        f"{sum(len(story.topics) > 1 for story in english)} in several topics"
    )
    print(f"[news] stories: {news['en'].status} ({reason or counts})")
    return news, len(by_id)


def todays_observations(
    today: date, news: News, local: bool, replay: bool
) -> tuple[bool, dict[Language, Day]]:
    """Writes the day's observations, once, after its stories are saved.

    Returns False when they could not be written and should be retried, and the
    observations.
    """
    day = today.isoformat()
    read = partial(store.read, local=local)
    if news["en"].reason == "error":
        print("[news] day: the stories failed, so no observations yet")
        return True, {language: Day(status="skipped", reason="error") for language in LANGUAGES}
    files = {language: f"{day}/{language}/day.json" for language in LANGUAGES}
    if not (local or replay):
        found = {language: read(file) for language, file in files.items()}
        if all(text and Day.model_validate_json(text).reason != "error" for text in found.values()):
            print("[news] day: already saved, not made again")
            return True, {
                language: Day.model_validate_json(text) for language, text in found.items()
            }
    before = sum(usage.cost for usage in claude.spent)
    try:
        days = observe(day, news["en"].stories, read)
    except Exception as error:  # the stories are saved; only the observations are retried
        print(f"[news] day: failed: {error!r}")
        days = {language: Day(status="skipped", reason="error") for language in LANGUAGES}
    cost = round(sum(usage.cost for usage in claude.spent) - before, 4)
    for language, file in files.items():
        days[language].cost = cost
        store.write(file, days[language].model_dump_json(indent=2), local)
    written = days["en"]
    counts = f"{len(written.observations)} observations, {len(written.notes)} notes"
    print(f"[news] day: {written.reason or counts}")
    return written.reason != "error", days


def record(day: str, news: News, days: dict[Language, Day], articles: int, seconds: float) -> None:
    """Saves what a local run made and cost to `out/<date>/run.json`, so two runs of
    the same day can be compared after a prompt change."""
    stories = {language: news[language].stories for language in LANGUAGES}
    english = stories["en"]

    def words(texts: list[str]) -> float:
        return round(sum(len(text.split()) for text in texts) / len(texts), 1) if texts else 0

    steps: dict[str, dict[str, float]] = {}
    for usage in claude.spent:
        step = "write" if usage.label.startswith("story") else usage.label
        totals = steps.setdefault(step, {"calls": 0, "cost": 0.0})
        totals["calls"] += 1
        totals["cost"] = round(totals["cost"] + usage.cost, 4)
        for kind in claude.PRICE:
            totals[kind] = totals.get(kind, 0) + getattr(usage, kind)
    summary = {
        "day": day,
        "seconds": round(seconds),
        "cost": round(sum(usage.cost for usage in claude.spent), 2),
        "steps": steps,
        "articles": articles,
        "stories": len(english),
        "top": sum(story.top for story in english),
        "continuing": sum(bool(story.previous) for story in english),
        "in_several_topics": sum(len(story.topics) > 1 for story in english),
        "by_topic": {topic: sum(topic in story.topics for story in english) for topic in TOPICS},
        "summary_words": {
            language: words([story.summary for story in stories[language]])
            for language in LANGUAGES
        },
        "headline_words": {
            language: words([story.headline for story in stories[language]])
            for language in LANGUAGES
        },
        "observations": len(days["en"].observations),
        "notes": len(days["en"].notes),
    }
    store.write(f"{day}/run.json", json.dumps(summary, indent=2), local=True)


def run(args: list[str]) -> None:
    """`job [--local] [--day YYYY-MM-DD]`.

    `--day` remakes a past day's stories and observations from the articles saved
    for it, without reading the feeds: to rebuild past days, oldest first, or to
    compare prompt changes on the same articles.
    """
    options = list(args)
    local = "--local" in options
    if local:
        options.remove("--local")
    replay = None
    if options[:1] == ["--day"] and len(options) >= 2:
        replay = date.fromisoformat(options[1])
        options = options[2:]
    # A mistyped option must not fall through to a run against the real bucket.
    if options:
        raise SystemExit(f"Unknown arguments: {', '.join(options)}")

    started = time.monotonic()
    # The briefing is dated by the morning it is sent, in the schedule's timezone.
    today = replay or datetime.now(ZoneInfo("America/New_York")).date()
    news, articles = todays_news(today, local, replay is not None)
    observed, days = todays_observations(today, news, local, replay is not None)
    cost = sum(usage.cost for usage in claude.spent)
    print(f"[news] done: {len(news['en'].stories)} stories, ${cost:.2f}")
    if local:
        record(today.isoformat(), news, days, articles, time.monotonic() - started)
    if news["en"].reason == "error" or not observed:
        # A failing exit makes Cloud Run retry the job; what is saved is not made again.
        failed = "the stories" if news["en"].reason == "error" else "the observations"
        raise SystemExit(f"[news] failed: {failed}")


def main() -> None:
    """The `job` command."""
    run(sys.argv[1:])
