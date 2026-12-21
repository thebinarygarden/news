# CLAUDE.md

**news** is the daily briefing at `news.binarygarden.com`: one page that shows a day's
stories by topic, with their sources, in English and Spanish.

## Commands

```bash
cd web
pnpm dev                      # page on :3000 (vite), server on :3001
pnpm build && pnpm start      # the built page, served by the server
pnpm typecheck && pnpm test   # tests fake the bucket; they never reach it
```

## Layout

- `web/src/` is the page: a single React page built with Vite. No Next.js, no router
  library.
- `web/server/` is the server: Hono, run by Node directly from TypeScript. It serves
  `dist/` and two JSON routes, `/api/days` and `/api/days/:day?lang=`.
- `web/shared/files.ts` holds the shape of every briefing file and of what the server
  returns. The page and the server both import it.
- `job/` is the daily job that writes the briefing: Python, with its own `CLAUDE.md`.

## Infrastructure

- A push to `main` touching `web/` deploys the Cloud Run service `bg-news`, which runs as
  `bg-news-runtime` (read-only on the bucket). A push touching `job/` updates the Cloud Run
  Job `bg-news-job`, which runs as `bg-news-job-runtime` and is started at 06:00
  `America/New_York` by `bg-news-scheduler`.
- CI signs in to GCP keylessly as `bg-cicd`, which only deploys. Never run anything as
  `bg-cicd`. Cloud resources are created by hand, not by CI.

## Rules

- The address is the state: `/<day>?topic=&story=&lang=`. `/` is the latest day. Changing
  topic or story replaces the address; changing day pushes it. `lang` only mirrors the
  reader's language, so a link made in another language opens in theirs.
- Imports name the file with its extension (`./day.ts`), because Node runs the server's
  TypeScript as it is. For the same reason, use only syntax that can be erased: no enums
  and no parameter properties.
- The file shapes are a contract with the job (`job/src/job/files.py`). Change both
  in one commit.
- The server never writes the bucket. A file from an earlier day never changes, so it is
  kept in memory.
- Model text is shown as text. Article links come from the job's article files, never from
  a story's own words.
- flora tokens and components only, no Tailwind and no hardcoded colors. The site is
  monochrome: no product hue. Page scaffolding is plain classes in `web/src/app.css`.
- Read `flora/docs/DESIGN.md` before anything visual and `flora/docs/I18N.md` before
  touching translation. Every string is in both `web/src/i18n/en.json` and `es.json`.
- `web/src/components/site-chrome.tsx` exports `SiteNav`, `SiteActions` and `SiteFoot`, as
  in flora's site and trunk.
- Files and folders are kebab-case.
