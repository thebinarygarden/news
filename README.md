# news

The day's news, summarized each morning with its sources, in English and Spanish. It is a
Binary Garden project, served at `news.binarygarden.com`.

- `web/` is the page and the small server behind it. The server reads the briefing files
  from a private bucket and hands the page one day at a time.
- `job/` is the program that writes those files each morning. It collects headlines from
  news feeds and asks Claude to summarize them. Its own [README](job/README.md) says how
  to run it.

## Running the page

You need Node 24, pnpm 12 and a Google sign-in that can read the `binarygarden-news` bucket
(`gcloud auth application-default login`).

```bash
cd web
pnpm install
pnpm dev          # the page on http://localhost:3000, the server on :3001
pnpm build && pnpm start   # the built page served by the server on :3001
pnpm typecheck && pnpm test
```

The tests use a made-up bucket and never reach the real one.

## License

news is licensed under the GNU Affero General Public License, version 3 or any later
version (`AGPL-3.0-or-later`). You can use, change and sell it. If you distribute a
modified version, or run one that people use over a network, you must make its source
code available to them under the same license. The full text is in [LICENSE](LICENSE).
