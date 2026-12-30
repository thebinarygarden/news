import { expect, test } from 'vitest';
import { loadDay, type Read } from '../server/day.ts';

const story = (headline: string, more: Record<string, unknown> = {}) => ({
  headline,
  summary: '',
  topics: ['world'],
  top: false,
  article_ids: [],
  thread: '',
  previous: null,
  ...more,
});

// A bucket of three days: a story on the 16th continues one from the 15th,
// which continues one from the 14th, in another topic.
const files: Record<string, unknown> = {
  '2026-12-14/en/stories.json': {
    status: 'published',
    stories: [story('first', { topics: ['business'], thread: '2026-12-14/1' })],
  },
  '2026-12-15/en/stories.json': {
    status: 'published',
    stories: [
      story('other'),
      story('second', { thread: '2026-12-14/1', previous: '2026-12-14/1' }),
    ],
  },
  '2026-12-16/en/stories.json': {
    status: 'published',
    stories: [
      story('third', {
        summary: 'what happened',
        topics: ['world', 'business'],
        top: true,
        article_ids: ['a1', 'b1'],
        thread: '2026-12-14/1',
        previous: '2026-12-15/2',
      }),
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
  '2026-12-16/articles/business.json': [
    { id: 'b1', title: 'b title', url: 'https://example.net', publisher: 'Biz' },
  ],
  '2026-12-16/en/day.json': {
    observations: { world: 'the world today' },
    notes: [{ text: 'a note', story: 1 }],
  },
};
const read: Read = async <T>(path: string) => (files[path] as T) ?? null;

test('a day holds its stories, numbered, with their pasts across topics', async () => {
  const day = await loadDay(read, '2026-12-16', 'en');
  expect(day.stories).toHaveLength(1);
  const [third] = day.stories;
  expect(third?.number).toBe(1);
  expect(third?.topics).toEqual(['world', 'business']);
  expect(third?.top).toBe(true);
  expect(third?.history).toEqual([
    { date: '2026-12-15', number: '2', topic: 'world', headline: 'second' },
    { date: '2026-12-14', number: '1', topic: 'business', headline: 'first' },
  ]);
  expect(day.observations).toEqual({ world: 'the world today' });
  expect(day.notes).toEqual([{ text: 'a note', story: 1 }]);
});

test('only cited articles are sent, from any topic, with only what the page shows', async () => {
  const day = await loadDay(read, '2026-12-16', 'en');
  expect(day.articles).toEqual([
    { id: 'a1', title: 'a title', url: 'https://example.com', publisher: 'Example' },
    { id: 'b1', title: 'b title', url: 'https://example.net', publisher: 'Biz' },
  ]);
});

test('a day without files is empty, not an error', async () => {
  const day = await loadDay(read, '2026-12-01', 'es');
  expect(day).toEqual({
    stories: [],
    articles: [],
    observations: {},
    notes: [],
    cost: null,
  });
});

test("a day's cost is what its stories and its observations cost together", async () => {
  const costed: Read = async <T>(path: string) =>
    ({
      '2026-12-30/en/stories.json': { status: 'published', stories: [], cost: 2.53 },
      '2026-12-30/en/day.json': { observations: {}, notes: [], cost: 0.29 },
    })[path] as T ?? null;
  expect((await loadDay(costed, '2026-12-30', 'en')).cost).toBeCloseTo(2.82);
  // a day made before costs were recorded
  expect((await loadDay(read, '2026-12-16', 'en')).cost).toBeNull();
});
