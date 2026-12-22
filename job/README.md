# news job

The daily job behind [news.binarygarden.com](https://news.binarygarden.com). Each morning
it reads free news feeds, has Claude write the stories in English and Spanish, and saves
them as JSON files that the site in `web/` reads.

## What a run does

1. **Collect.** Save every article from the last 26 hours of each topic's feeds. Only
   headlines and feed descriptions are read, never the article pages.
2. **Summarize.** Claude picks each topic's top stories and writes them in both languages.
   Every story cites the articles it came from. Top stories (`general`) come last, chosen
   from their own feeds and every article the other topics' stories cite.
3. **Reflect.** Claude reads the whole day and writes a thought for each topic, plus a few
   notes on single stories.

## Topics and sources

About 330 free feeds from 240 publishers on every continent, in English, Spanish,
Portuguese, French, Arabic and more: Claude reads them all and writes in English and
Spanish.

| Topic | Feeds | Publishers |
|---|---|---|
| `general` (top stories) | 6 | 6 |
| `world` | 170 | 145 |
| `business` | 36 | 35 |
| `technology` | 31 | 31 |
| `science` | 20 | 19 |
| `health` | 16 | 16 |
| `sports` | 28 | 24 |
| `entertainment` | 26 | 25 |

- Each feed gives at most its 10 newest items, so no one publisher crowds out the rest.
- Publishers run by a government or speaking for one side are listed in `AFFILIATIONS`.
  Claude is told who they are, so a claim only they make is attributed, not stated as fact.
- `technology` also reads the Hacker News front page.

The feeds are listed in `src/job/feeds.py`.

## What it writes

Files go to the `binarygarden-news` bucket. Their shapes are in `src/job/files.py`,
and `web/shared/files.ts` holds the same shapes for the site: change both in one commit.

| File | Holds |
|---|---|
| `<date>/articles/<topic>.json` | Every article collected, cited or not |
| `<date>/<language>/<topic>.json` | The topic's stories |
| `<date>/<language>/day.json` | A thought per topic, and notes on stories |

- A story has a headline, a summary and the ids of its articles.
- English and Spanish hold the same stories in the same order.
- A story that continues an earlier one points to it in `previous`.
- A topic with no stories is marked `skipped`, with a reason.

## Running it

Run from this folder (`job/`). It needs [uv](https://docs.astral.sh/uv/), which installs
the right Python and the dependencies on first run.

```bash
uv run job                     # all topics
uv run job world technology    # some topics
uv run job --local health      # save to out/
```

- A normal run writes to the real bucket.
- A topic already saved today is skipped.
- Use `--local` to save the output locally. Useful for prompt changes.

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
