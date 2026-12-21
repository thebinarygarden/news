import { expect, test } from 'vitest';
import { loadDay, type Read } from '../server/day.ts';

// A bucket of three days: a story on the 16th continues one from the 15th,
// which continues one from the 14th.
const files: Record<string, unknown> = {
  '2026-12-14/en/world.json': {
    status: 'published',
    stories: [
      {
        headline: 'first',
        summary: '',
        article_ids: [],
        thread: '2026-12-14/world/1',
        previous: null,
      },
    ],
  },
  '2026-12-15/en/world.json': {
    status: 'published',
    stories: [
      { headline: 'other', summary: '', article_ids: [], thread: '', previous: null },
      {
        headline: 'second',
        summary: '',
        article_ids: [],
        thread: '2026-12-14/world/1',
        previous: '2026-12-14/world/1',
      },
    ],
  },
  '2026-12-16/en/world.json': {
    status: 'published',
    stories: [
      {
        headline: 'third',
        summary: 'what happened',
        article_ids: ['a1'],
        thread: '2026-12-14/world/1',
        previous: '2026-12-15/world/2',
      },
    ],
  },
  '2026-12-16/articles/world.json': [
    {
      id: 'a1',
      title: 'a title',
      url: 'https://example.com',
      publisher: 'Example',
      description: 'what the feed said',
    },
    { id: 'a2', title: 'not cited', url: 'https://example.org', publisher: 'Other' },
  ],
  '2026-12-16/en/day.json': {
    thoughts: [{ text: 'a thought', stories: ['world/1'] }],
    topic_thoughts: { world: 'the world today' },
  },
};
const read: Read = async <T>(path: string) => (files[path] as T) ?? null;

test('a day holds its thoughts and every topic', async () => {
  const day = await loadDay(read, '2026-12-16', 'en');
  expect(day.thoughts).toEqual([{ text: 'a thought', stories: ['world/1'] }]);
  expect(Object.keys(day.topics)).toHaveLength(8);
  expect(day.topics.world.stories[0]?.headline).toBe('third');
  expect(day.topics.world.articles[0]?.publisher).toBe('Example');
  expect(day.topics.world.thought).toBe('the world today');
});

test('a topic sends only the articles its stories cite, and what the page shows', async () => {
  const day = await loadDay(read, '2026-12-16', 'en');
  expect(day.topics.world.articles).toEqual([
    { id: 'a1', title: 'a title', url: 'https://example.com', publisher: 'Example' },
  ]);
});

test("a story's earlier days come newest first", async () => {
  const day = await loadDay(read, '2026-12-16', 'en');
  expect(day.topics.world.histories).toEqual([
    [
      { date: '2026-12-15', topic: 'world', number: '2', headline: 'second' },
      { date: '2026-12-14', topic: 'world', number: '1', headline: 'first' },
    ],
  ]);
});

test('a topic or day that was not written is empty, not an error', async () => {
  const day = await loadDay(read, '2026-12-16', 'en');
  expect(day.topics.health).toEqual({
    stories: [],
    articles: [],
    histories: [],
    thought: null,
  });
  const none = await loadDay(read, '2026-01-01', 'es');
  expect(none.thoughts).toEqual([]);
  expect(none.topics.world.stories).toEqual([]);
});
