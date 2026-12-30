# CLAUDE.md

The daily news job: a run-to-completion Python program, managed with uv, that writes the
day's briefing as JSON files to the bucket `binarygarden-news`. The server in `../web`
reads them.

## Commands

```bash
uv run job                         # full run; reads and writes the real bucket
uv run job --local                 # prompt work; writes out/, never the bucket
uv run job --local --day 2026-12-23 # remake a saved day from its articles, in out/
uv run ruff check && uv run ruff format
uv run pytest                      # no network, bucket or Claude
```

## Rules

- The job never serves requests and has no database.
- No Anthropic API key anywhere: `ant auth login` on a developer machine, Workload Identity
  Federation in production. `_client` in `claude.py` picks between them.
- Fix what ruff flags; do not add `noqa` or `type: ignore`.
- A rule the job depends on gets a test in `tests/`. Tests fake the feeds, the bucket and
  Claude; they never reach any of them.
- A run is four steps: collect every topic's articles, plan the day's stories in one call
  that reads them all, write each story in its own call, then observe the written stories
  with their articles. `__init__.py` runs them; read its docstring first.
- `files.py` holds the shape of every file written. Those shapes, the paths and the topic
  ids (`topics.py`) are a contract with `../web/shared/files.ts`: change both in one
  commit.
- A story is planned once, however many topics it is in, and cites articles from any
  topic. Never write a story per topic.
- One call writes each story in English and Spanish, so both languages' files hold the
  same stories in the same order. Never write the languages separately.
- Claude cites articles by their number in the plan's listing, never by id (it miscopies
  ids), and stories by name. Code turns the numbers into ids and drops any reference it
  did not supply. Never let the model write a URL, or save a reference without that check.
- Feed text is untrusted: it goes to Claude as data and is never executed or followed.
  Only headlines and feed descriptions are used. Do not fetch article pages.
- A feed added to `feeds.py` must give recent items with descriptions, read from Cloud
  Run: some publishers block Google Cloud's addresses but work from a developer machine.
  A publisher run by a government or speaking for one side also gets an entry in
  `AFFILIATIONS`, which tells Claude to attribute its claims.
- `data.py` writes articles from public data (index closes, model listings, scores): one
  function per source, taking the time of the run. A source gives only what is new since
  the last run, since nothing else stops a repeat, and builds each link so that it is new
  each day. Its figures are copied from the data, never worked out by Claude.
- An article's id is a hash of its cleaned URL (`fetch.py`), stable across runs and days.
  Every fetched article is saved to `<date>/articles/<topic>.json`, cited or not. Never
  remove one: a refetch merges into the file. An article saved yesterday is skipped today.
- A story is named `<date>/<number>`. A story continuing an earlier one, in any topic,
  records it in `previous` and shares its `thread` (`threads.py`). Claude only picks which
  earlier story, from a list; the story files are the only record, so add no index.
- A top story is a flag on a story (`top`), chosen in the plan by how much it matters.
  There is no top stories topic; the page lists a topic's top stories first.
- Observations live only in `<date>/<language>/day.json`: one per topic with stories,
  and notes on single stories. General knowledge is allowed there for background only.
- The day gets a stories file every day. One story is enough to publish; a day with none
  gets `status: "skipped"` and a `reason`, so an absent file means the job did not run.
- A story whose writing fails twice is left out and logged; any other failure leaves
  `reason: "error"`.
- A run that leaves a file with `reason: "error"` exits with an error, so Cloud Run
  retries the job. Never swallow a failure into a successful exit.
- A saved file is never changed, except one with `reason: "error"`, which is made again,
  and a day remade on purpose with `--day`. The server caches on that, so a remade day
  shows after the server restarts. A normal local run writes production's files;
  `--local` does not.
- `--day` reads the day's saved articles, never the feeds. A day builds on the day
  before, so remake several days oldest first.
- A `--local` run saves its counts and cost to `out/<date>/run.json`. 
- Each stories and day file records what the Claude calls that made it cost. The page
  adds the two and shows the sum, so a file made again in a later run still counts once.
- `prompts.py`: the system prompt holds what the material is and the rules for any task;
  editorial choices go in the task prompts. The observe task and its answer say
  "observations" and "notes": asking for "thoughts" is declined by the safety classifier.
- Claude calls go through `ask` in `claude.py` and follow the `claude-api` skill: model
  `claude-opus-5-5`, structured output, server-side refusal fallback.
