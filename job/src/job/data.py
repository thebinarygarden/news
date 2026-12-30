"""Articles written by code from public data, not read from a publisher's feed.

Each source below reads one free JSON, CSV or XML address and returns articles like
a feed's: a title, a description, a link a reader can open and a publisher. The
figures in a description are copied from the data, so a story can state them. A
source gives only what is new since the last run, as a feed's window does, so
nothing is reported twice. A source that fails is logged and skipped.
"""

import csv
import json
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

import feedparser

from job.fetch import WINDOW, Article, _get, plain_text
from job.topics import Topic

EASTERN = ZoneInfo("America/New_York")


def _yesterday(now: datetime) -> date:
    """The day before the briefing's, which is dated in the schedule's timezone."""
    return now.astimezone(EASTERN).date() - timedelta(days=1)


def _long(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


def _change(now: float, before: float) -> str:
    percent = (now - before) / before * 100
    if round(percent, 2) == 0:
        return "unchanged"
    return f"{'up' if percent > 0 else 'down'} {abs(percent):.2f}%"


# ------------------------------------------------------------- technology

OPENROUTER = "https://openrouter.ai/api/v1/models"


def hosted_models(now: datetime) -> list[Article]:
    """Models newly offered through OpenRouter, which lists closed and open ones with
    their prices. A model's batch, free and other variants are one model."""
    found: dict[str, Article] = {}
    models = json.loads(_get(OPENROUTER))["data"]
    for model in sorted(models, key=lambda model: ":" in model["id"]):
        created = datetime.fromtimestamp(model["created"], UTC)
        slug = model["id"].split(":")[0]
        # A name starting with "~" is an alias that follows another model.
        if created < now - WINDOW or slug.startswith("~") or slug in found:
            continue
        design = model.get("architecture") or {}
        price = model.get("pricing") or {}
        weights = model.get("hugging_face_id")
        facts = [
            f"Listed on OpenRouter on {_long(created.date())}.",
            f"Reads {', '.join(design.get('input_modalities') or ['text'])}; "
            f"writes {', '.join(design.get('output_modalities') or ['text'])}.",
            f"Context of {model.get('context_length') or 0:,} tokens.",
            f"${float(price.get('prompt') or 0) * 1e6:,.2f} per million input tokens and "
            f"${float(price.get('completion') or 0) * 1e6:,.2f} per million output tokens.",
            f"Open weights, published on Hugging Face as {weights}."
            if weights
            else "Weights not published.",
            f"Its maker's description: {model.get('description') or 'none given'}",
        ]
        found[slug] = Article(
            title=f"New AI model: {model['name']}",
            description=plain_text(" ".join(facts)),
            url=f"https://openrouter.ai/{slug}",
            publisher="OpenRouter",
            published=created,
        )
    return list(found.values())


HUGGING_FACE = "https://huggingface.co/api"
# A model is reported once, when it is this old: by then its likes show whether it
# matters, which they cannot on its first day.
SETTLED = timedelta(days=2)
MIN_LIKES = 100


def open_models(now: datetime) -> list[Article]:
    """Open models published two days ago that are among Hugging Face's 100 most
    trending. A model built on another (quantized, fine-tuned, "uncensored") is
    left out."""
    fields = ("cardData", "createdAt", "likes", "downloads", "safetensors", "pipeline_tag")
    address = f"{HUGGING_FACE}/models?sort=trendingScore&direction=-1&limit=100" + "".join(
        f"&expand[]={field}" for field in fields
    )
    articles = []
    for model in json.loads(_get(address)):
        created = datetime.fromisoformat(model["createdAt"])
        author, _, name = model["id"].partition("/")
        card = model.get("cardData") or {}
        if not now - SETTLED - WINDOW <= created < now - SETTLED:
            continue
        if model.get("likes", 0) < MIN_LIKES or card.get("base_model"):
            continue
        facts = [f"Published on Hugging Face by {author} on {_long(created.date())}."]
        if task := model.get("pipeline_tag"):
            facts.append(f"Task: {task.replace('-', ' ')}.")
        if total := (model.get("safetensors") or {}).get("total"):
            size = f"{total / 1e9:.1f} billion" if total >= 1e9 else f"{total / 1e6:.0f} million"
            facts.append(f"Its weight files hold {size} parameters.")
        facts.append(f"License: {card.get('license') or 'not stated'}.")
        facts.append(
            f"{model['likes']:,} likes and {model.get('downloads', 0):,} downloads in two days."
        )
        articles.append(
            Article(
                title=f"New open AI model: {name}, from {author}",
                description=" ".join(facts),
                url=f"https://huggingface.co/{model['id']}",
                publisher="Hugging Face",
                published=created,
            )
        )
    return articles


PAPERS = 5


def papers(now: datetime) -> list[Article]:
    """The research papers Hugging Face's readers voted highest yesterday."""
    day = _yesterday(now)
    listed = json.loads(_get(f"{HUGGING_FACE}/daily_papers?date={day}&limit=100"))
    listed.sort(key=lambda entry: entry["paper"].get("upvotes", 0), reverse=True)
    return [
        Article(
            title=f"Research paper: {entry['paper']['title']}",
            description=plain_text(
                f"{entry['paper'].get('upvotes', 0)} votes on Hugging Face's daily papers of "
                f"{_long(day)}. Abstract: {entry['paper'].get('summary', '')}"
            ),
            url=f"https://huggingface.co/papers/{entry['paper']['id']}",
            publisher="Hugging Face",
            published=now,
        )
        for entry in listed[:PAPERS]
    ]


EXPLOITED = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"


def exploited_flaws(now: datetime) -> list[Article]:
    """Software flaws the US cybersecurity agency added yesterday to its list of those
    attackers are known to be using."""
    day = _yesterday(now)
    return [
        Article(
            title=f"Flaw under attack: {flaw['vulnerabilityName']}",
            description=plain_text(
                f"CISA, the US cybersecurity agency, added {flaw['cveID']} to its catalog of "
                f"vulnerabilities known to be exploited on {_long(day)}. "
                f"{flaw['shortDescription']} Use in ransomware: "
                f"{flaw.get('knownRansomwareCampaignUse', 'Unknown').lower()}. US federal "
                f"agencies must fix it by {flaw['dueDate']}."
            ),
            url=f"https://nvd.nist.gov/vuln/detail/{flaw['cveID']}",
            publisher="CISA",
            published=now,
        )
        for flaw in json.loads(_get(EXPLOITED))["vulnerabilities"]
        if flaw["dateAdded"] == day.isoformat()
    ]


# --------------------------------------------------------------- business

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart"
INDEXES = {
    "S&P 500 (New York)": "^GSPC",
    "Nasdaq Composite (New York)": "^IXIC",
    "Dow Jones Industrial Average (New York)": "^DJI",
    "FTSE 100 (London)": "^FTSE",
    "DAX (Frankfurt)": "^GDAXI",
    "Euro Stoxx 50 (euro area)": "^STOXX50E",
    "Nikkei 225 (Tokyo)": "^N225",
    "Hang Seng (Hong Kong)": "^HSI",
    "Shanghai Composite": "000001.SS",
    "Nifty 50 (India)": "^NSEI",
    "S&P/BMV IPC (Mexico)": "^MXX",
    "Bovespa (Brazil)": "^BVSP",
}


def _last_close(symbol: str, now: datetime) -> str | None:
    """An index's latest finished session, if it closed since the last run: its
    close and the change from the close before."""
    chart = json.loads(_get(f"{YAHOO}/{quote(symbol)}?range=10d&interval=1d"))
    result = chart["chart"]["result"][0]
    hours = result["meta"]["currentTradingPeriod"]["regular"]
    # A day's bar is stamped with its opening time, so it closes a session later.
    session = timedelta(seconds=hours["end"] - hours["start"])
    closes = [
        (datetime.fromtimestamp(opened, UTC) + session, close)
        for opened, close in zip(
            result["timestamp"], result["indicators"]["quote"][0]["close"], strict=True
        )
        if close is not None
    ]
    finished = [(closed, close) for closed, close in closes if closed <= now]
    if len(finished) < 2 or finished[-1][0] < now - WINDOW:
        return None
    (_, before), (closed, close) = finished[-2:]
    return f"{_long(closed.date())}: {close:,.2f}, {_change(close, before)}"


def indexes(now: datetime) -> list[Article]:
    """The stock indexes whose sessions closed since the last run, as one article."""

    def last(listing: tuple[str, str]) -> str | None:
        name, symbol = listing
        try:
            close = _last_close(symbol, now)
        except Exception as error:  # one index missing must not cost the others
            print(f"[news] indexes: skipped {name}: {error}")
            return None
        return close and f"{name}, {close}."

    with ThreadPoolExecutor(max_workers=6) as pool:
        closes = [close for close in pool.map(last, INDEXES.items()) if close]
    if not closes:
        return []
    return [
        Article(
            title="Stock indexes at their latest close",
            description="Each index's closing level and its change from the close before. "
            + " ".join(closes),
            url=f"https://finance.yahoo.com/markets/world-indices/#{_yesterday(now)}",
            publisher="Yahoo Finance",
            published=now,
        )
    ]


TREASURY = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates"
MATURITIES = {"3 Mo": "3-month", "2 Yr": "2-year", "10 Yr": "10-year", "30 Yr": "30-year"}


def treasury_yields(now: datetime) -> list[Article]:
    """Yesterday's US Treasury yields, beside those of the day before."""
    day = _yesterday(now)
    rows = list(
        csv.DictReader(
            _get(
                f"{TREASURY}/daily-treasury-rates.csv/{day.year}/all"
                f"?type=daily_treasury_yield_curve&field_tdr_date_value={day.year}&_format=csv"
            )
            .decode()
            .splitlines()
        )
    )
    # Newest first. The first days of a year have no day before in the same file.
    if len(rows) < 2 or rows[0]["Date"] != f"{day:%m/%d/%Y}":
        return []
    today, before = rows[0], rows[1]
    yields = "; ".join(
        f"{name} {today[column]}% ({before[column]}% the day before)"
        for column, name in MATURITIES.items()
    )
    return [
        Article(
            title=f"US Treasury yields on {_long(day)}",
            description=f"The yield on US government debt at the close, by maturity: {yields}.",
            url=f"{TREASURY}/TextView?type=daily_treasury_yield_curve"
            f"&field_tdr_date_value_month={day:%Y%m}#{day}",
            publisher="US Treasury",
            published=now,
        )
    ]


ECB = "https://www.ecb.europa.eu/stats"
CURRENCIES = {
    "USD": "US dollars",
    "GBP": "British pounds",
    "JPY": "Japanese yen",
    "CNY": "Chinese yuan",
    "MXN": "Mexican pesos",
    "BRL": "Brazilian reais",
}


def exchange_rates(now: datetime) -> list[Article]:
    """Yesterday's European Central Bank reference rates for the euro."""
    day = _yesterday(now)
    text = _get(f"{ECB}/eurofxref/eurofxref-hist-90d.xml").decode()
    days = {
        when: {code: float(rate) for code, rate in re.findall(r'currency="(\w+)" rate="(.+?)"', of)}
        for when, of in re.findall(r'<Cube time="(.+?)">(.*?)</Cube>', text, re.DOTALL)
    }
    earlier = sorted(when for when in days if when < day.isoformat())
    if day.isoformat() not in days or not earlier:
        return []
    today, before = days[day.isoformat()], days[earlier[-1]]
    rates = "; ".join(
        f"{today[code]:,.4f} {name} ({_change(today[code], before[code])})"
        for code, name in CURRENCIES.items()
        if code in today and code in before
    )
    return [
        Article(
            title=f"Euro reference exchange rates on {_long(day)}",
            description="What one euro bought at the European Central Bank's daily reference "
            f"rate, and the change from the rate before: {rates}.",
            url=f"{ECB}/policy_and_exchange_rates/euro_reference_exchange_rates/html/"
            f"index.en.html#{day}",
            publisher="European Central Bank",
            published=now,
        )
    ]


# ------------------------------------------------------------------ health

OUTBREAKS = (
    "https://www.who.int/api/news/diseaseoutbreaknews?$top=10&$orderby=PublicationDate%20desc"
)


def outbreaks(now: datetime) -> list[Article]:
    """The World Health Organization's new Disease Outbreak News reports."""
    articles = []
    for report in json.loads(_get(OUTBREAKS))["value"]:
        published = datetime.fromisoformat(report["PublicationDate"])
        if published < now - WINDOW:
            continue
        articles.append(
            Article(
                title=f"WHO outbreak report: {report['Title']}",
                description=plain_text(report.get("Summary") or report.get("Overview") or ""),
                url="https://www.who.int/emergencies/disease-outbreak-news/item/"
                + report["UrlName"],
                publisher="World Health Organization",
                published=published,
            )
        )
    return articles


# ------------------------------------------------------------------- world

QUAKES = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_week.geojson"


def earthquakes(now: datetime) -> list[Article]:
    """The earthquakes the US Geological Survey rates as significant."""
    articles = []
    for quake in json.loads(_get(QUAKES))["features"]:
        facts = quake["properties"]
        struck = datetime.fromtimestamp(facts["time"] / 1000, UTC)
        if struck < now - WINDOW:
            continue
        depth = quake["geometry"]["coordinates"][2]
        details = [
            f"A magnitude {facts['mag']} earthquake struck {facts['place']} at "
            f"{struck:%H:%M} UTC on {_long(struck.date())}, {depth:.0f} km deep."
        ]
        if facts.get("alert"):
            details.append(f"USGS impact alert level: {facts['alert']}.")
        if facts.get("felt"):
            details.append(f"{facts['felt']:,} people reported feeling it to USGS.")
        if facts.get("tsunami"):
            details.append("A tsunami message was issued.")
        articles.append(
            Article(
                title=f"Earthquake: {facts['title']}",
                description=" ".join(details),
                url=facts["url"],
                publisher="USGS",
                published=struck,
            )
        )
    return articles


DISASTERS = "https://www.gdacs.org/xml/rss.xml"


def disasters(now: datetime) -> list[Article]:
    """Disasters the UN and EU's alert system rates orange or red: those likely to
    need international help. Most of its alerts are green and are left out."""
    articles = []
    for alert in feedparser.parse(_get(DISASTERS)).entries:
        stamp = alert.get("published_parsed")
        if not stamp or alert.get("gdacs_alertlevel") not in ("Orange", "Red"):
            continue
        published = datetime(*stamp[:6], tzinfo=UTC)
        if published < now - WINDOW:
            continue
        articles.append(
            Article(
                title=plain_text(alert["title"]),
                description=plain_text(alert.get("summary", "")),
                url=alert["link"],
                publisher="GDACS",
                published=published,
            )
        )
    return articles


MOST_READ = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access"
PAGES = 25


def most_read(now: datetime) -> list[Article]:
    """Yesterday's most read English Wikipedia pages: what people were looking up."""
    day = _yesterday(now)
    pages = json.loads(_get(f"{MOST_READ}/{day:%Y/%m/%d}"))["items"][0]["articles"]
    # Wikipedia's own pages (the main page, search, "Wikipedia:…") are not subjects.
    subjects = [
        page for page in pages if page["article"] != "Main_Page" and ":" not in page["article"]
    ][:PAGES]
    listed = "; ".join(
        f"{page['article'].replace('_', ' ')} ({page['views']:,})" for page in subjects
    )
    return [
        Article(
            title=f"Most read on English Wikipedia on {_long(day)}",
            description=f"Pages by number of views: {listed}.",
            url=f"https://pageviews.wmcloud.org/topviews/?project=en.wikipedia.org&date={day}",
            publisher="Wikipedia",
            published=now,
        )
    ]


# ----------------------------------------------------------------- science

LAUNCHES = "https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=10&format=json"


def launches(now: datetime) -> list[Article]:
    """Rocket launches set for the next day."""
    articles = []
    for launch in json.loads(_get(LAUNCHES))["results"]:
        liftoff = datetime.fromisoformat(launch["net"])
        if not now <= liftoff < now + timedelta(days=1):
            continue
        mission = launch.get("mission") or {}
        articles.append(
            Article(
                title=f"Launch scheduled: {launch['name']}",
                description=plain_text(
                    f"{launch['launch_service_provider']['name']} plans to launch at "
                    f"{liftoff:%H:%M} UTC on {_long(liftoff.date())} from "
                    f"{launch['pad']['location']['name']}. Status: {launch['status']['name']}. "
                    f"{mission.get('description') or ''}"
                ),
                url=f"https://spacelaunchnow.me/launch/{launch['slug']}",
                publisher="Launch Library",
                published=now,
            )
        )
    return articles


# ------------------------------------------------------------------ sports

SCORES = "https://site.api.espn.com/apis/site/v2/sports"
# ESPN's name for each competition, and its scoreboard page on espn.com.
COMPETITIONS = {
    "soccer/eng.1": "soccer/scoreboard/_/league/eng.1",
    "soccer/esp.1": "soccer/scoreboard/_/league/esp.1",
    "soccer/ita.1": "soccer/scoreboard/_/league/ita.1",
    "soccer/ger.1": "soccer/scoreboard/_/league/ger.1",
    "soccer/mex.1": "soccer/scoreboard/_/league/mex.1",
    "soccer/uefa.champions": "soccer/scoreboard/_/league/uefa.champions",
    "soccer/conmebol.libertadores": "soccer/scoreboard/_/league/conmebol.libertadores",
    "basketball/nba": "nba/scoreboard/_",
    "football/nfl": "nfl/scoreboard/_",
    "baseball/mlb": "mlb/scoreboard/_",
    "hockey/nhl": "nhl/scoreboard/_",
}


def _results(competition: str, page: str, now: datetime) -> list[Article]:
    day = _yesterday(now)
    board = json.loads(_get(f"{SCORES}/{competition}/scoreboard?dates={day:%Y%m%d}"))
    results = []
    for event in board["events"]:
        if not event["status"]["type"]["completed"]:
            continue
        sides = sorted(event["competitions"][0]["competitors"], key=lambda side: side["homeAway"])
        home, away = sides[1], sides[0]
        results.append(
            f"{home['team']['displayName']} {home['score']}, "
            f"{away['team']['displayName']} {away['score']}"
        )
    if not results:
        return []
    name = board["leagues"][0]["name"]
    return [
        Article(
            title=f"{name} results, {_long(day)}",
            description=f"Final scores, home side first: {'; '.join(results)}.",
            url=f"https://www.espn.com/{page}/date/{day:%Y%m%d}",
            publisher="ESPN",
            published=now,
        )
    ]


def scores(now: datetime) -> list[Article]:
    """Yesterday's final scores, one article per competition that played."""

    def results(listing: tuple[str, str]) -> list[Article]:
        try:
            return _results(*listing, now)
        except Exception as error:  # one competition missing must not cost the others
            print(f"[news] scores: skipped {listing[0]}: {error}")
            return []

    with ThreadPoolExecutor(max_workers=6) as pool:
        return [article for found in pool.map(results, COMPETITIONS.items()) for article in found]


Source = Callable[[datetime], list[Article]]
SOURCES: dict[Topic, list[Source]] = {
    "world": [earthquakes, disasters, most_read],
    "business": [indexes, treasury_yields, exchange_rates],
    "technology": [hosted_models, open_models, papers, exploited_flaws],
    "science": [launches],
    "health": [outbreaks],
    "sports": [scores],
}


def fetch_data(topic: Topic) -> list[Article]:
    """Every data article for one topic."""
    now = datetime.now(UTC)
    sources = SOURCES.get(topic, [])
    with ThreadPoolExecutor(max_workers=4) as pool:
        waiting = [(source.__name__, pool.submit(source, now)) for source in sources]
    articles = []
    for name, future in waiting:
        try:
            found = future.result()
        except Exception as error:  # one bad source must not stop the run
            print(f"[news] {topic}: skipped {name}: {error}")
            continue
        print(f"[news] {topic}: {len(found)} from {name}")
        articles += found
    return articles
