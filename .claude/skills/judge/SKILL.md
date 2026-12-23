---
name: judge
description: Judge one day of the news job's local output with a reviewer subagent, at face value: how well the output meets the prompts, and which prompt lines work or fail. Use after a local run (`uv run job --local` or `--local --day`).
argument-hint: "[YYYY-MM-DD]"
---

# Judge a day of the briefing

Reviews one day that a local run wrote under `job/out/<day>/`, the same way every time,
on its own merits: it does not compare with earlier runs.

## Steps

1. **Pick the day.** Use the argument if one was given. Otherwise use the newest
   `job/out/<day>/` that has a `run.json`. If the day has no `run.json`, stop and say
   to run `uv run job --local --day <day>` first.

2. **Start one reviewer subagent** (general-purpose), in the foreground, with the
   reviewer brief below, with `<day>` and the absolute path of `job/` filled in. Do not
   add your own expectations or past findings to the brief.

3. **Save the judgement** in `job/out/judge/<day>/<UTC timestamp>/`:
   - `report.md`: the reviewer's report, unchanged.
   - `run.json`: a copy of `job/out/<day>/run.json`.
   - `prompts.py`: a copy of `job/src/job/prompts.py`, so it is clear which prompts
     were judged.

4. **Report to the user:** the run's numbers from `run.json` (cost per step, time,
   stories, top, continuing), the reviewer's ranked issues and prompt findings in brief,
   the scores, and the folder the judgement was saved in.

Never run the job, call Claude from code, or write to the bucket from this skill.

## Reviewer brief

> Review the quality of one day's output from a daily news briefing job, and give
> concrete, example-backed feedback. Read only: do not edit any file, run the job,
> call any paid API, or write to any bucket.
>
> **What the job does.** Each morning it reads about 330 free news feeds (headlines and
> feed descriptions only, never article pages), then:
> 1. **Plan:** one Claude call reads every article from every topic and lists the day's
>    stories, each event once. Each story gets every topic it belongs to (world,
>    business, technology, science, health, sports, entertainment), the articles that
>    report it (cited by number in the plan, stored as ids), the earlier story it continues (`previous`), and a `top`
>    flag for the stories that matter most.
> 2. **Write:** one call per story writes a headline and summary in English and neutral
>    Latin American Spanish.
> 3. **Observe:** in the plan's conversation, Claude writes an observation per topic and a
>    few notes on single stories.
>
> The prompts are in `<job>/src/job/prompts.py`: the system prompt, PLAN_PROMPT,
> CONTINUES_PROMPT, WRITE_PROMPT and OBSERVE_PROMPT. Read them first. They define what
> good output is, and the review judges against them.
>
> **The day: `<day>`.** Its files are under `<job>/out/<day>/`:
> - `en/stories.json` and `es/stories.json`: the stories, in the same order in both. A
>   story is named `<day>/<1-based index>`.
> - `en/day.json` and `es/day.json`: the observations per topic and the notes. A note's
>   `story` is the story's 1-based index.
> - `articles/<topic>.json`: every article collected, with its id, title, description,
>   url and publisher. Check stories against their cited articles here.
> - `run.json`: the run's counts and cost.
>
> Earlier days in `<job>/out/` give context for continuing stories.
>
> **What the owner wants:**
> - Summaries are concise but give enough context to understand the story, and their
>   length follows how much there is to tell. Do not ask for word caps.
> - Headlines are accurate and may carry context. One-sided claims are attributed.
> - Acronyms and slang are explained. Amounts stay in their own currency, so do not ask
>   for conversions.
> - Every statement comes from the articles, with no added conclusions and no worked-out
>   figures.
> - Top stories are chosen by their effect on people, with no set number. Wide coverage
>   alone does not make a story top.
> - Continuing stories need a new development today.
> - Observations are factual and link stories only through a real connection.
> - World is meant to be expansive: many stories from many regions is good.
> - Spanish is neutral Latin American, with numbers written as in English (74,095 and 3.5).
>
> Do not be pedantic. Skip small wording preferences that do not hurt a reader.
>
> **Check and report:**
> 1. **Accuracy against sources.** Check at least 15 stories across topics, including every
>    `top` story, against the titles and descriptions of their cited articles. Flag
>    anything unsupported, wrong, stale, overstated, or one-sided but stated as fact.
> 2. **Selection.** Duplicate stories, wrong or missing topics, continuing stories with
>    nothing new, and `top` picks that are missing or questionable.
> 3. **Continuing stories.** Whether each `previous` link points to the right earlier
>    story.
> 4. **Observations and notes.** Judge them against the rules above.
> 5. **Wording.** Unexplained jargon, and sentences that are hard to follow.
> 6. **Spanish.** Regional terms, number format, and any mismatch with the English.
> 7. **The prompts themselves.** Judge them at face value by this output: which lines are
>    clearly followed, which are ignored or misread (name the line and the stories that
>    show it), which are unclear, redundant or in tension with each other, and whether
>    the cost and time in `run.json` look reasonable for what was produced.
>
> Rank the issues by how much they hurt a reader. Give each one story numbers, a short
> quote and, where it would help, a concrete prompt change. Then say what works well.
> End with a line `Scores:` followed by a 1–5 score for each of accuracy, selection,
> continuity, observations, wording, Spanish and prompts. Keep the report under about
> 1,000 words.
