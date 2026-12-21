"""News, the daily news briefing.

`job [--local] [topic ...]`
With no topics, runs all of them.

A run has three steps, and `files.py` describes what each one writes:

1. Collect each topic's articles from its feeds and save all of them.
2. Summarize each topic into stories, in English and Spanish at once. A story
   that continues one from an earlier day is tied to it (`threads.py`).
   `general`, the day's top stories, comes last: it is chosen from its own
   feeds and every article the other topics' stories cite.
3. Reflect on the whole day once every topic is saved: a thought for each
   topic, and notes on single stories.

A file already saved for today is loaded instead of being made again, so a
second run in a day costs nothing. A file that records an error is the
exception: it is made again, and a run that leaves one behind exits with an
error so that the job is retried.

`--local` is for trying out prompt changes: it reads and writes the same files
under `out/`, never the bucket, and always makes today's files again.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import date, datetime, timedelta
from functools import partial
from zoneinfo import ZoneInfo

from job import store
from job.fetch import Article, fetch_topic
from job.files import Briefing, Day
from job.reflect import reflect
from job.summarize import summarize_topic
from job.threads import open_threads
from job.topics import LANGUAGES, TOPICS, Language, Topic

News = dict[Topic, dict[Language, Briefing]]


def todays_news(today: date, selected: list[Topic], local: bool) -> News:
    """Today's briefing for every selected topic, loaded if saved and made if not."""
    day = today.isoformat()
    read = partial(store.read, local=local)

    def saved(topic: Topic) -> dict[Language, Briefing] | None:
        """Today's files for the topic, if every language is saved without an error."""
        if local:
            return None
        briefings = {}
        for language in LANGUAGES:
            text = read(f"{day}/{language}/{topic}.json")
            briefing = Briefing.model_validate_json(text) if text else None
            if briefing is None or briefing.reason == "error":
                return None
            briefings[language] = briefing
        return briefings

    def cited_elsewhere() -> list[Article]:
        """Every article today's stories in the other topics cite, as saved."""
        found: dict[str, Article] = {}
        for topic in TOPICS:
            text = read(f"{day}/en/{topic}.json")
            if topic == "general" or not text:
                continue
            stories = Briefing.model_validate_json(text).stories
            cited = {article_id for story in stories for article_id in story.article_ids}
            for row in json.loads(read(f"{day}/articles/{topic}.json") or "[]"):
                if row["id"] in cited:
                    fields = {key: row[key] for key in ("title", "description", "url", "publisher")}
                    published = datetime.fromisoformat(row["published"])
                    found[row["id"]] = Article(**fields, published=published)
        return list(found.values())

    def collect(topic: Topic) -> list[Article]:
        """Fetches the topic's articles and saves all of them, cited in a story or not.

        An article that yesterday's stories cited is left out, so a late or
        re-dated article is not reported twice. Stories point at articles by
        id, so an article already in today's file is kept: a later run that no
        longer sees it must not break a saved story.
        """
        yesterday = read(f"{today - timedelta(days=1)}/en/{topic}.json")
        reported = {
            article_id
            for story in (Briefing.model_validate_json(yesterday).stories if yesterday else [])
            for article_id in story.article_ids
        }
        fetched = fetch_topic(topic) + (cited_elsewhere() if topic == "general" else [])
        unique = {article.id: article for article in fetched}.values()
        articles = [article for article in unique if article.id not in reported]
        file = f"{day}/articles/{topic}.json"
        earlier = None if local else read(file)
        rows = {row["id"]: row for row in json.loads(earlier)} if earlier else {}
        for article in articles:
            rows[article.id] = {**asdict(article), "published": article.published.isoformat()}
        store.write(file, json.dumps(list(rows.values()), indent=2, ensure_ascii=False), local)
        return articles

    def make(topic: Topic, waiting: list[Topic] | None = None) -> dict[Language, Briefing]:
        stories, reason = None, None
        if waiting:
            # Top stories are chosen from every topic, so they wait for a failed one.
            print(f"[news] {topic}: waits for {', '.join(waiting)}")
            reason = "error"
        elif not (articles := collect(topic)):
            reason = "no_articles"
        else:
            try:
                earlier = open_threads(today, topic, read)
                stories = summarize_topic(day, topic, articles, earlier)
                if not stories["en"]:
                    reason = "no_stories"
            except Exception as error:  # one failed topic must not cost the rest
                print(f"[news] {topic}: failed: {error!r}")
                reason = "error"
        briefings = {}
        for language in LANGUAGES:
            if reason:
                briefings[language] = Briefing(status="skipped", reason=reason)
            else:
                briefings[language] = Briefing(status="published", stories=stories[language])
            text = briefings[language].model_dump_json(indent=2)
            store.write(f"{day}/{language}/{topic}.json", text, local)
        continuing = sum(bool(story.previous) for story in briefings["en"].stories)
        outcome = reason or f"{len(briefings['en'].stories)} stories, {continuing} continuing"
        print(f"[news] {topic}: {briefings['en'].status} ({outcome})")
        return briefings

    with ThreadPoolExecutor(max_workers=len(selected)) as pool:
        # Results come back in the order of `selected`.
        news = dict(zip(selected, pool.map(saved, selected), strict=True))
        for topic in [topic for topic, briefings in news.items() if briefings]:
            print(f"[news] {topic}: already saved, not made again")
        pending = [topic for topic, briefings in news.items() if briefings is None]
        rest = [topic for topic in pending if topic != "general"]
        news.update(zip(rest, pool.map(make, rest), strict=True))
    if "general" in pending:
        failed = [topic for topic in rest if news[topic]["en"].reason == "error"]
        news["general"] = make("general", failed)
    return news


def todays_thoughts(today: date, news: News, local: bool) -> bool:
    """Writes the day's thoughts, once, when every topic of the day is saved.

    Returns False when the thoughts could not be written and should be retried.
    """
    day = today.isoformat()
    read = partial(store.read, local=local)

    if set(news) != set(TOPICS):
        print("[news] day: thoughts are written by a run of every topic, not this one")
        return True
    if any(briefings["en"].reason == "error" for briefings in news.values()):
        print("[news] day: a topic failed, so no thoughts yet")
        return True
    files = {language: f"{day}/{language}/day.json" for language in LANGUAGES}
    if not local:
        found = [read(file) for file in files.values()]
        if all(text and Day.model_validate_json(text).reason != "error" for text in found):
            print("[news] day: already saved, not made again")
            return True
    try:
        days = reflect(day, {topic: briefings["en"] for topic, briefings in news.items()}, read)
    except Exception as error:  # the briefings are saved; only the thoughts are retried
        print(f"[news] day: failed: {error!r}")
        days = {language: Day(status="skipped", reason="error") for language in LANGUAGES}
    for language, file in files.items():
        store.write(file, days[language].model_dump_json(indent=2), local)
    written = days["en"]
    reason = written.reason
    counts = f"{len(written.topic_thoughts)} topic thoughts, {len(written.thoughts)} story notes"
    print(f"[news] day: {reason or counts}")
    return reason != "error"


def run(args: list[str]) -> None:
    # A mistyped --local must not fall through to a run against the real bucket.
    if unknown := [arg for arg in args if arg.startswith("--") and arg != "--local"]:
        raise SystemExit(f"Unknown options: {', '.join(unknown)}")
    asked = [arg for arg in args if not arg.startswith("--")]
    if unknown := [arg for arg in asked if arg not in TOPICS]:
        raise SystemExit(f"Unknown topics: {', '.join(unknown)}")
    selected = [topic for topic in TOPICS if topic in asked] or list(TOPICS)
    local = "--local" in args

    # The briefing is dated by the morning it is sent, in the schedule's timezone.
    today = datetime.now(ZoneInfo("America/New_York")).date()
    news = todays_news(today, selected, local)
    thoughts_written = todays_thoughts(today, news, local)
    failed = [topic for topic, briefings in news.items() if briefings["en"].reason == "error"]
    published = sum(briefings["en"].status == "published" for briefings in news.values())
    print(f"[news] done: {published} of {len(news)} topics published")
    if failed or not thoughts_written:
        # A failing exit makes Cloud Run retry the job; what is saved is not made again.
        raise SystemExit(f"[news] failed: {', '.join(failed) or "the day's thoughts"}")


def main() -> None:
    """The `job` command."""
    run(sys.argv[1:])
