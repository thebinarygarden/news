import { readFile } from 'node:fs/promises';
import { serve } from '@hono/node-server';
import { serveStatic } from '@hono/node-server/serve-static';
import { Hono } from 'hono';
import { isLocale } from '../shared/files.ts';
import { loadDay } from './day.ts';
import { listDays, read } from './store.ts';

// Serves the built page (`dist/`) and the briefing it shows. Paths are
// relative to the folder the server is started from.

const app = new Hono();

app.get('/api/days', async (c) => c.json(await listDays()));

app.get('/api/days/:day', async (c) => {
  const day = c.req.param('day');
  const lang = c.req.query('lang') ?? 'en';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !isLocale(lang)) return c.notFound();
  return c.json(await loadDay(read, day, lang));
});

app.all('/api/*', (c) => c.notFound());

app.use('/*', serveStatic({ root: './dist' }));
// A built file that is gone is missing, not the page.
app.all('/assets/*', (c) => c.notFound());

// Every other address is the page: it reads the day and topic from the address.
app.get('/*', async (c) => c.html(await readFile('./dist/index.html', 'utf8')));

const port = Number(process.env.PORT ?? 3001);
serve({ fetch: app.fetch, port }, () =>
  console.log(`news on http://localhost:${port}`)
);
