"""Tests for news's own logic. Nothing here reaches the network, the
bucket or Claude: files live in a dict, and the feed and Claude steps are faked."""

import gzip
import importlib
import json
from datetime import UTC, date, datetime

import pytest

import job
from job import data, fetch
from job.feeds import AFFILIATIONS, FEEDS
from job.fetch import Article
from job.files import Day, Note, Stories, Story
from job.plan import Planned, _answer, check_plan
from job.threads import Earlier, history, open_threads
from job.topics import LANGUAGES, TOPICS
from job.write import Text, Written

TODAY = date(2026, 12, 20)
# The modules, not the functions the `job` package exports under their names.
plan_module = importlib.import_module("job.plan")
observe_module = importlib.import_module("job.observe")


def story(
    headline: str,
    articles: list[str],
    thread: str,
    previous: str | None = None,
    topics: tuple = ("world",),
) -> Story:
    return Story(
        headline=headline,
        summary="...",
        topics=list(topics),
        article_ids=articles,
        thread=thread,
        previous=previous,
    )


def stories(*made: Story) -> str:
    return Stories(status="published", stories=list(made)).model_dump_json()


def article(url: str, description: str = "") -> Article:
    return Article(
        title=url,
        description=description,
        url=url,
        publisher="p",
        published=datetime(2026, 12, 19, tzinfo=UTC),
    )


def earlier(name: str, thread: str | None = None) -> Earlier:
    return Earlier(
        name=name, thread=thread or name, previous=None, topics=["world"], headline="h", summary="s"
    )


def drafts(earlier_stories: list[Earlier], *planned: dict) -> list:
    answer = _answer(earlier_stories)
    base = {"label": "l", "topics": ["world"], "top": False}
    return answer(stories=[{**base, **given} for given in planned]).stories


# ---------------------------------------------------------------- threads


def test_open_threads_gives_the_latest_story_of_each_thread_in_any_topic_from_the_last_week():
    files = {
        "2026-12-12/en/stories.json": stories(story("too old", ["a"], "2026-12-12/1")),
        "2026-12-17/en/stories.json": stories(story("first", ["b"], "2026-12-17/1")),
        # 2026-12-18 is missing: the job did not run that day.
        "2026-12-19/en/stories.json": stories(
            story("other", ["c"], "2026-12-19/1", topics=("health",)),
            story("second", ["d"], "2026-12-17/1", previous="2026-12-17/1"),
        ),
    }
    found = open_threads(TODAY, files.get)
    assert [(s.name, s.thread, s.topics) for s in found] == [
        ("2026-12-19/1", "2026-12-19/1", ["health"]),
        ("2026-12-19/2", "2026-12-17/1", ["world"]),
    ]


def test_history_follows_a_thread_back_past_a_week_oldest_first():
    files = {}
    previous = None
    for day in range(1, 11):
        files[f"2026-12-{day:02d}/en/stories.json"] = stories(
            story(f"day {day}", ["a"], "2026-12-01/1", previous)
        )
        previous = f"2026-12-{day:02d}/1"
    chain = history("2026-12-10/1", files.get)
    assert [s.headline for s in chain] == [f"day {day}" for day in range(1, 11)]


def test_history_starts_after_a_gap_when_an_earlier_file_is_gone():
    files = {
        "2026-12-19/en/stories.json": stories(
            story("kept", ["a"], "2026-12-18/1", previous="2026-12-18/1")
        )
    }
    assert [s.headline for s in history("2026-12-19/1", files.get)] == ["kept"]


# ------------------------------------------------- checks after Claude plans


def test_unknown_and_repeated_article_numbers_and_topics_are_dropped():
    a, b = article("https://x/a"), article("https://x/b")
    planned = check_plan(
        drafts(
            [],
            {"articles": [9]},
            {"articles": [1, 9, 1, 2], "topics": ["world", "business", "world"]},
        ),
        {1: a.id, 2: b.id},
        [],
    )
    assert len(planned) == 1
    assert planned[0].article_ids == [a.id, b.id]
    assert planned[0].topics == ["world", "business"]


def test_claude_cannot_name_a_topic_or_earlier_story_that_does_not_exist():
    with pytest.raises(ValueError):
        drafts([], {"articles": [1], "topics": ["general"]})
    with pytest.raises(ValueError):
        drafts([earlier("2026-12-19/1")], {"articles": [1], "continues": "2026-12-19/9"})


def test_a_story_may_continue_one_from_another_topic_once():
    a = article("https://x/a")
    before = Earlier("2026-12-19/2", "2026-12-17/1", None, ["business"], "h", "s")
    claim = {"articles": [1], "continues": before.name}
    planned = check_plan(drafts([before], claim, claim), {1: a.id}, [before])
    assert [p.continues for p in planned] == [before, None]


# ------------------------------------------------------------ a whole run


@pytest.fixture
def run(monkeypatch):
    """Runs news against a dict of files, with the feeds and Claude faked."""

    class Run:
        files: dict[str, str] = {}
        articles = [article("https://x/a")]
        data: list[Article] = []  # articles made from public data, added to every topic
        planned: list[Planned] | None = None  # None: one story citing the first article
        plans = 0
        written: list[str] = []
        observed: list = []
        failing: set[str] = set()  # steps that fail: "plan", "write", "observe"

        def fetch(self, topic):
            return list(self.articles)

        def go(self, today=TODAY, replay=False):
            news, _ = job.todays_news(today, local=False, replay=replay)
            observed, _ = job.todays_observations(today, news, local=False, replay=replay)
            return news, observed

    state = Run()
    state.files, state.written, state.observed, state.failing = {}, [], [], set()

    def plan(articles, earlier_stories):
        state.plans += 1
        if "plan" in state.failing:
            raise RuntimeError("Claude is down")
        first = next(found[0] for found in articles.values() if found)
        planned = state.planned or [Planned("l", ["world"], True, [first.id], None)]
        return planned

    def write_story(planned, articles, read, label):
        state.written.append(planned.label)
        if "write" in state.failing or planned.label == "broken":
            raise RuntimeError("Claude is down")
        text = Text(headline=planned.label, summary="s")
        return Written(en=text, es=text)

    def observe(day, made, read):
        state.observed.append(day)
        if "observe" in state.failing:
            raise RuntimeError("Claude is down")
        written = Day(
            status="published", observations={"world": "w"}, notes=[Note(text="n", story=1)]
        )
        return {language: written for language in LANGUAGES}

    monkeypatch.setattr(job.store, "read", lambda path, local: state.files.get(path))
    monkeypatch.setattr(
        job.store, "write", lambda path, text, local: state.files.__setitem__(path, text)
    )
    monkeypatch.setattr(job, "fetch_topic", lambda topic: state.fetch(topic))
    monkeypatch.setattr(job, "fetch_data", lambda topic: list(state.data))
    monkeypatch.setattr(job, "plan", plan)
    monkeypatch.setattr(job, "write_story", write_story)
    monkeypatch.setattr(job, "observe", observe)
    return state


def saved(run, language="en", day="2026-12-20") -> Stories:
    return Stories.model_validate_json(run.files[f"{day}/{language}/stories.json"])


def test_a_run_writes_one_file_of_stories_per_language_and_observes_them(run):
    run.go()
    assert all(saved(run, language).stories for language in LANGUAGES)
    assert run.observed == ["2026-12-20"]
    assert Day.model_validate_json(run.files["2026-12-20/es/day.json"]).observations == {
        "world": "w"
    }


def test_each_file_records_what_its_own_claude_calls_cost(run, monkeypatch):
    def usage(label: str, output: int) -> job.claude.Usage:
        return job.claude.Usage(label, input=0, cache_write=0, cache_read=0, output=output)

    monkeypatch.setattr(job.claude, "spent", [usage("plan", 100_000)])  # $2.00 of output
    real = job.observe

    def observe(day, made, read):
        job.claude.spent.append(usage("day", 50_000))  # $1.00
        return real(day, made, read)

    monkeypatch.setattr(job, "observe", observe)
    run.go()
    assert saved(run).cost == 2.0
    assert Day.model_validate_json(run.files["2026-12-20/es/day.json"]).cost == 1.0


def test_a_second_run_in_a_day_makes_nothing_again(run):
    run.go()
    before = dict(run.files)
    run.go()
    assert run.plans == 1 and len(run.observed) == 1
    assert run.files == before


def test_a_story_in_several_topics_is_written_once(run):
    a = run.articles[0]
    run.planned = [Planned("chips", ["world", "business", "technology"], True, [a.id], None)]
    run.go()
    assert run.written == ["chips"]
    assert saved(run).stories[0].topics == ["world", "business", "technology"]


def test_a_story_that_fails_twice_is_left_out_and_the_rest_renumbered(run):
    a = run.articles[0]
    run.planned = [
        Planned("broken", ["world"], False, [a.id], None),
        Planned("fine", ["world"], False, [a.id], None),
    ]
    run.go()
    assert sorted(run.written) == ["broken", "broken", "fine"]
    assert [(s.headline, s.thread) for s in saved(run).stories] == [("fine", "2026-12-20/1")]


def test_a_continuing_story_joins_the_earlier_storys_thread(run):
    a = run.articles[0]
    before = Earlier("2026-12-19/2", "2026-12-17/1", None, ["business"], "h", "s")
    run.planned = [Planned("l", ["world"], False, [a.id], before)]
    run.go()
    made = saved(run).stories[0]
    assert (made.previous, made.thread) == ("2026-12-19/2", "2026-12-17/1")


def test_failed_stories_are_made_again_and_observations_wait_for_them(run):
    run.failing = {"plan"}
    news, observed = run.go()
    assert news["en"].reason == "error" and observed
    assert "2026-12-20/en/day.json" not in run.files

    run.failing = set()
    news, observed = run.go()
    assert news["en"].status == "published" and observed and run.plans == 2


def test_failed_observations_are_made_again_without_planning_again(run):
    run.failing = {"observe"}
    _, observed = run.go()
    assert not observed
    assert Day.model_validate_json(run.files["2026-12-20/en/day.json"]).reason == "error"

    run.failing = set()
    _, observed = run.go()
    # The stories were saved, so they are not planned again.
    assert observed and run.plans == 1


def test_an_article_reported_yesterday_is_skipped_today(run):
    run.go(today=date(2026, 12, 19))
    news, _ = run.go()
    assert news["en"].reason == "no_articles"


def test_an_article_saved_yesterday_but_never_reported_is_still_used(run):
    run.failing = {"plan"}
    run.go(today=date(2026, 12, 19))
    run.failing = set()
    news, _ = run.go()
    assert news["en"].status == "published"


def test_a_replay_remakes_a_day_from_its_saved_articles_without_the_feeds(run):
    run.go()
    saved = run.files[f"{TODAY}/articles/world.json"]
    run.articles = []  # the feeds have nothing now; a replay must not read them
    news, observed = run.go(replay=True)
    assert run.plans == 2 and observed
    assert news["en"].stories[0].article_ids == [article("https://x/a").id]
    assert run.files[f"{TODAY}/articles/world.json"] == saved


def test_a_refetch_keeps_the_articles_already_saved_today(run):
    run.failing = {"plan"}
    run.go()
    run.failing, run.articles = set(), [article("https://x/later")]
    run.go()
    rows = json.loads(run.files["2026-12-20/articles/world.json"])
    assert [row["url"] for row in rows] == ["https://x/a", "https://x/later"]


# ------------------------------------------------------------ the plan call


def test_plan_reads_descriptions_cut_short_at_a_word(monkeypatch):
    long = "word " * 100
    asked = []

    def ask(request, answer, label):
        asked.append(request)
        return answer.model_validate({"stories": []})

    monkeypatch.setattr(plan_module, "ask", ask)
    plan_module.plan({"world": [article("a", description=long)]}, [])
    listed = asked[0].split("<articles>")[1].split("</articles>")[0]
    assert "word " * 59 + "word…" in listed and long not in listed


def test_plan_shows_each_article_once_with_every_topic_it_came_from(monkeypatch):
    a, b = article("https://x/a"), article("https://x/b")
    asked = []

    def ask(request, answer, label):
        asked.append(request)
        return answer.model_validate(
            {"stories": [{"label": "l", "topics": ["world"], "top": False, "articles": [2]}]}
        )

    monkeypatch.setattr(plan_module, "ask", ask)
    planned = plan_module.plan({"world": [a], "business": [a, b]}, [])
    request = asked[0]
    # Each article is listed once, by number, with every topic it came from, and a
    # number Claude cites becomes that article's id.
    assert "1 | world, business |" in request and "2 | business |" in request
    assert a.id not in request and planned[0].article_ids == [b.id]


# ------------------------------------------------------------ observations


def test_observations_naming_a_topic_without_stories_or_no_real_story_are_dropped(monkeypatch):
    made = [story("one", [], "2026-12-20/1", topics=("world", "business"))]

    def ask(request, answer, label):
        given = {"en": "e", "es": "s"}
        return answer.model_validate(
            {
                "observations": [
                    {**given, "topic": "world"},
                    {**given, "topic": "world", "en": "again"},
                    {**given, "topic": "health"},
                ],
                "notes": [{**given, "story": 1}, {**given, "story": 2}],
            }
        )

    monkeypatch.setattr(observe_module, "ask", ask)
    days = observe_module.observe("2026-12-20", made, {}.get)
    assert days["en"].observations == {"world": "e"}
    assert days["es"].notes == [Note(text="s", story=1)]


def test_observations_see_each_story_with_its_own_articles(monkeypatch):
    asked = []

    def ask(request, answer, label):
        asked.append(request)
        return answer.model_validate({"observations": [], "notes": []})

    monkeypatch.setattr(observe_module, "ask", ask)
    cited = {"id": "a1", "publisher": "P", "title": "Cited", "description": "d"}
    other = {"id": "a2", "publisher": "Q", "title": "Uncited", "description": "d"}
    files = {"2026-12-20/articles/world.json": json.dumps([cited, other])}
    observe_module.observe("2026-12-20", [story("one", ["a1"], "2026-12-20/1")], files.get)
    assert "P | Cited | d" in asked[0] and "Uncited" not in asked[0]


# ------------------------------------------------------------ feeds


def test_a_feed_sent_compressed_is_read(monkeypatch):
    rss = b"<rss><channel><item><title>t</title></item></channel></rss>"

    class Response:
        headers = {"Content-Encoding": "gzip"}

        def read(self):
            return gzip.compress(rss)

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(fetch.urllib.request, "urlopen", lambda *_, **__: Response())
    assert fetch._get("https://example.com/feed") == rss


def test_every_affiliation_names_a_publisher_in_the_feeds():
    publishers = {feed.publisher for feeds in FEEDS.values() for feed in feeds}
    assert set(AFFILIATIONS) <= publishers


def test_every_topic_has_feeds():
    assert set(FEEDS) == set(TOPICS)


# ------------------------------------------------------------- data

NOW = datetime(2026, 12, 30, 11, tzinfo=UTC)  # 06:00 in New York: yesterday is the 29th


def served(monkeypatch, answer) -> None:
    """Every address the data sources read answers with `answer`, as JSON, or as it is."""
    body = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
    monkeypatch.setattr(data, "_get", lambda url: body)


def test_a_data_article_joins_the_feeds_articles(run):
    run.data = [article("https://x/data")]
    run.go()
    saved_ids = {row["id"] for row in json.loads(run.files["2026-12-20/articles/world.json"])}
    assert saved_ids == {article("https://x/a").id, article("https://x/data").id}


def test_a_data_source_that_fails_is_skipped(monkeypatch):
    def broken(now):
        raise RuntimeError("down")

    monkeypatch.setattr(data, "SOURCES", {"world": [broken, lambda now: [article("https://x/a")]]})
    assert [found.url for found in data.fetch_data("world")] == ["https://x/a"]


def test_every_data_source_feeds_a_real_topic():
    assert set(data.SOURCES) <= set(TOPICS)


def test_a_hosted_model_is_listed_once_when_new_and_never_by_an_alias(monkeypatch):
    def model(name, created):
        return {"id": name, "name": name, "created": created.timestamp(), "pricing": {}}

    served(
        monkeypatch,
        {
            "data": [
                model("lab/new:batch", NOW),
                model("lab/new", NOW),
                model("~lab/latest", NOW),
                model("lab/old", datetime(2026, 12, 1, tzinfo=UTC)),
            ]
        },
    )
    assert [found.url for found in data.hosted_models(NOW)] == ["https://openrouter.ai/lab/new"]


def test_an_open_model_is_reported_once_at_two_days_old_unless_built_on_another(monkeypatch):
    def model(name, created, likes=500, base=None):
        return {
            "id": f"lab/{name}",
            "createdAt": created,
            "likes": likes,
            "cardData": {"license": "mit", "base_model": base},
        }

    served(
        monkeypatch,
        [
            model("settled", "2026-12-28T10:00:00.000Z"),
            model("too-new", "2026-12-29T12:00:00.000Z"),
            model("reported-earlier", "2026-12-26T10:00:00.000Z"),
            model("unnoticed", "2026-12-28T10:00:00.000Z", likes=3),
            model("copy", "2026-12-28T10:00:00.000Z", base="other/settled"),
        ],
    )
    found = data.open_models(NOW)
    assert [model.url for model in found] == ["https://huggingface.co/lab/settled"]
    assert "License: mit." in found[0].description


def chart(*closes: float | None) -> dict:
    """An index whose sessions open at 14:30 UTC and last 6.5 hours, one a day up to
    the 30th."""
    opened = datetime(2026, 12, 30, 14, 30, tzinfo=UTC).timestamp()
    stamps = [opened - 86400 * back for back in reversed(range(len(closes)))]
    hours = {"regular": {"start": opened, "end": opened + 23400}}
    return {
        "chart": {
            "result": [
                {
                    "meta": {"currentTradingPeriod": hours},
                    "timestamp": stamps,
                    "indicators": {"quote": [{"close": list(closes)}]},
                }
            ]
        }
    }


def test_an_index_reports_its_last_finished_session_against_the_one_before(monkeypatch):
    # At 11:00 UTC on the 30th that day's session has not opened: the 29th is the last.
    served(monkeypatch, chart(100.0, 110.0, 105.0))
    assert data._last_close("^X", NOW) == "29 December 2026: 110.00, up 10.00%"


def test_an_index_that_has_not_closed_since_the_last_run_is_left_out(monkeypatch):
    # No close on the 29th, a holiday: the 28th was reported the day before.
    served(monkeypatch, chart(100.0, 110.0, None, None))
    assert data._last_close("^X", NOW) is None


def test_treasury_yields_are_given_only_for_yesterday(monkeypatch):
    head = b'Date,"3 Mo","2 Yr","10 Yr","30 Yr"\n'
    served(monkeypatch, head + b"12/29/2026,4.47,4.85,5.07,5.46\n12/28/2026,4.50,4.85,5.04,5.44\n")
    [found] = data.treasury_yields(NOW)
    assert "10-year 5.07% (5.04% the day before)" in found.description
    served(monkeypatch, head + b"12/28/2026,4.50,4.85,5.04,5.44\n12/24/2026,4.46,4.85,5.04,5.43\n")
    assert data.treasury_yields(NOW) == []


def test_exchange_rates_compare_yesterday_with_the_rate_before(monkeypatch):
    served(
        monkeypatch,
        b'<Cube><Cube time="2026-12-30"><Cube currency="USD" rate="1.0597"/></Cube>'
        b'<Cube time="2026-12-29"><Cube currency="USD" rate="1.1000"/></Cube>'
        b'<Cube time="2026-12-28"><Cube currency="USD" rate="1.0000"/></Cube></Cube>',
    )
    [found] = data.exchange_rates(NOW)
    assert "1.1000 US dollars (up 10.00%)" in found.description


def test_scores_give_finished_games_only_home_side_first(monkeypatch):
    def game(done, home, away):
        sides = [
            {"homeAway": "away", "score": away, "team": {"displayName": "Away"}},
            {"homeAway": "home", "score": home, "team": {"displayName": "Home"}},
        ]
        return {"status": {"type": {"completed": done}}, "competitions": [{"competitors": sides}]}

    board = {
        "leagues": [{"name": "League"}],
        "events": [game(True, "2", "1"), game(False, "0", "0")],
    }
    served(monkeypatch, board)
    [found] = data._results("soccer/x", "soccer/x", NOW)
    assert found.title == "League results, 29 December 2026"
    assert found.description == "Final scores, home side first: Home 2, Away 1."


def test_most_read_leaves_out_wikipedias_own_pages(monkeypatch):
    pages = [
        {"article": "Main_Page", "views": 9},
        {"article": "Special:Search", "views": 8},
        {"article": "Cuba", "views": 7},
    ]
    served(monkeypatch, {"items": [{"articles": pages}]})
    assert data.most_read(NOW)[0].description == "Pages by number of views: Cuba (7)."
