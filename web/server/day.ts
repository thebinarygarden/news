import {
  TOPICS,
  type Article,
  type Day,
  type DayFile,
  type Earlier,
  type Locale,
  type StoriesFile,
} from '../shared/files.ts';

/** Reads one of the job's files; null when it was not written. */
export type Read = <T>(path: string) => Promise<T | null>;

const getStories = (read: Read, date: string, locale: Locale) =>
  read<StoriesFile>(`${date}/${locale}/stories.json`);

/** The stories before one in its thread, newest first, from its `previous`. */
async function getHistory(read: Read, previous: string | null, locale: Locale) {
  const earlier: Earlier[] = [];
  let name = previous;
  while (name) {
    const [date = '', number = ''] = name.split('/');
    const story = (await getStories(read, date, locale))?.stories[
      Number(number) - 1
    ];
    if (!story?.topics[0]) break;
    earlier.push({ date, number, topic: story.topics[0], headline: story.headline });
    name = story.previous;
  }
  return earlier;
}

/** One day in one language: its stories, their articles and pasts, and its observations. */
export async function loadDay(
  read: Read,
  day: string,
  locale: Locale
): Promise<Day> {
  const [file, notes, collected] = await Promise.all([
    getStories(read, day, locale),
    // none when they were not written
    read<DayFile>(`${day}/${locale}/day.json`),
    // every article collected that day, cited or not, from every topic's file
    Promise.all(TOPICS.map((topic) => read<Article[]>(`${day}/articles/${topic}.json`))),
  ]);
  const stories = file?.stories ?? [];
  const histories = await Promise.all(
    stories.map((story) => getHistory(read, story.previous, locale))
  );
  // The page needs only the articles a story cites, and only what it shows of
  // them: a day collects far more than its stories use.
  const cited = new Set(stories.flatMap((story) => story.article_ids));
  const articles = new Map<string, Article>();
  for (const { id, title, url, publisher } of collected.flatMap((rows) => rows ?? [])) {
    if (cited.has(id)) articles.set(id, { id, title, url, publisher });
  }
  return {
    stories: stories.map((story, i) => ({
      ...story,
      number: i + 1,
      history: histories[i] ?? [],
    })),
    articles: [...articles.values()],
    observations: notes?.observations ?? {},
    notes: notes?.notes ?? [],
    cost: file?.cost === undefined ? null : file.cost + (notes?.cost ?? 0),
  };
}
