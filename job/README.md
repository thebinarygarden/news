# news job

The daily job behind [news.binarygarden.com](https://news.binarygarden.com). Each morning
it reads free news feeds, has Claude write the stories in English and Spanish, and saves
them as JSON files that the site in `web/` reads.

## What a run does

1. **Collect.** Save every article from the last 26 hours of each topic's feeds, and the
   articles the job writes itself from public data. Only headlines and feed descriptions
   are read, never the article pages.
2. **Plan.** Claude reads every article from every topic at once and lists the day's
   stories: each event once, with every topic it belongs to, every article that reports
   it, the earlier story it continues, and whether it is one of the day's top stories.
3. **Write.** Each story is written in its own call, in English and Spanish, from its own
   articles and its past.
4. **Observe.** From the written stories and their articles, Claude writes an
   observation for each topic, plus a few notes on single stories.

## Topics and sources

About 330 free feeds from 240 publishers on every continent, in English, Spanish,
Portuguese, French, Arabic and more: Claude reads them all and writes in English and
Spanish.

| Topic | Feeds | Publishers |
|---|---|---|
| `world` | 176 | 146 |
| `business` | 37 | 36 |
| `technology` | 37 | 37 |
| `science` | 20 | 19 |
| `health` | 16 | 16 |
| `sports` | 28 | 24 |
| `entertainment` | 26 | 25 |

- Each feed gives at most its 10 newest items, so no one publisher crowds out the rest.
- Publishers run by a government or speaking for one side are listed in `AFFILIATIONS`.
  Claude is told who they are, so a claim only they make is attributed, not stated as fact.
- `technology` also reads the Hacker News front page.

- `technology` also reads the blogs where AI makers announce their models. They are in
  `AFFILIATIONS` too, since each speaks for its own products.

The feeds are listed in `src/job/feeds.py`.

### Public data

Some news is published as data, not as articles. For these the job writes the article
itself, with the figures copied from the data, and Claude reads it beside the others.

| Topic | Source | Gives |
|---|---|---|
| `technology` | OpenRouter | AI models newly on offer, with price and context size |
| `technology` | Hugging Face | Open models two days old that are trending, and the day's most voted research papers |
| `technology` | CISA | Software flaws newly known to be under attack |
| `business` | Yahoo Finance | Stock indexes whose sessions closed since the last run |
| `business` | US Treasury | Yesterday's yields |
| `business` | European Central Bank | Yesterday's euro reference rates |
| `health` | World Health Organization | New outbreak reports |
| `world` | USGS | Significant earthquakes |
| `world` | GDACS | Orange and red disaster alerts |
| `world` | Wikipedia | Yesterday's most read pages, as a sign of what people were looking up |
| `science` | Launch Library | Launches set for the next day |
| `sports` | ESPN | Yesterday's final scores in eleven competitions |

- Each source gives only what is new since the last run, so nothing is reported twice.
- Yahoo Finance and ESPN are read through addresses they do not document. If one stops
  answering, the run goes on without it.
- A day with index closes gets one markets story in `business`.

The sources are in `src/job/data.py`.

## What it writes

Files go to the `binarygarden-news` bucket. Their shapes are in `src/job/files.py`,
and `web/shared/files.ts` holds the same shapes for the site: change both in one commit.

| File | Holds |
|---|---|
| `<date>/articles/<topic>.json` | Every article collected, cited or not |
| `<date>/<language>/stories.json` | The day's stories, each once |
| `<date>/<language>/day.json` | An observation per topic, and notes on stories |

- A story has a headline, a summary, its topics, whether it is a top story, and the ids of
  its articles.
- English and Spanish hold the same stories in the same order.
- A story that continues an earlier one points to it in `previous`.
- A day with no stories is marked `skipped`, with a reason.
- The stories file and the day file each record what the Claude calls that made them
  cost. The site shows their sum as the day's cost.

## Running it

Run from this folder (`job/`). It needs [uv](https://docs.astral.sh/uv/), which installs
the right Python and the dependencies on first run.

```bash
uv run job                          # the day's briefing
uv run job --local                  # save to out/
uv run job --local --day 2026-12-23   # remake a saved day from its articles
```

- A normal run writes to the real bucket.
- A day already saved is not made again.
- Use `--local` to save the output locally. Useful for prompt changes: it also saves the
  run's counts and cost to `out/<date>/run.json`.
- Use `--day` to remake a past day from the articles saved for it, without reading the
  feeds. Days build on the day before, so remake several oldest first.

To call Claude from your own machine, sign in once with Anthropic's CLI; the SDK then uses
that sign-in and there is no API key to store:

```bash
brew install anthropics/tap/ant
ant auth login
```

In production the job authenticates as its Google service account through Workload
Identity Federation, again with no stored key.

## Development

```bash
uv run ruff check
uv run ruff format
uv run pytest        # no network, bucket or Claude needed
```

## Deployment

Pushing a change under `job/` to `main` runs `.github/workflows/deploy-job.yaml`, which
builds the image `bg-images/bg-news-job` from this folder's `Dockerfile` and updates the
Cloud Run Job `bg-news-job`. The job runs as `bg-news-job-runtime`, and Cloud Scheduler
(`bg-news-scheduler`) starts it every morning at 06:00 Eastern.
