import {
  TOPICS,
  type Article,
  type Briefing,
  type Day,
  type DayFile,
  type Earlier,
  type Locale,
  type Topic,
  type TopicDay,
} from '../shared/files.ts';

/** Reads one of the job's files; null when it was not written. */
export type Read = <T>(path: string) => Promise<T | null>;

const getBriefing = (read: Read, date: string, locale: Locale, topic: string) =>
  read<Briefing>(`${date}/${locale}/${topic}.json`);

/** The stories before one in its thread, newest first, from its `previous`. */
async function getHistory(read: Read, previous: string | null, locale: Locale) {
  const earlier: Earlier[] = [];
  let name = previous;
  while (name) {
    const [date = '', topic = '', number = ''] = name.split('/');
    const story = (await getBriefing(read, date, locale, topic))?.stories[
      Number(number) - 1
    ];
    if (!story) break;
    earlier.push({ date, topic, number, headline: story.headline });
    name = story.previous;
  }
  return earlier;
}

async function loadTopic(
  read: Read,
  day: string,
  locale: Locale,
  topic: Topic,
  thought: string | null
): Promise<TopicDay> {
  const [briefing, collected] = await Promise.all([
    getBriefing(read, day, locale, topic),
    // every article collected for the topic that day, cited or not
    read<Article[]>(`${day}/articles/${topic}.json`),
  ]);
  const stories = briefing?.stories ?? [];
  const histories = await Promise.all(
    stories.map((story) => getHistory(read, story.previous, locale))
  );
  // The page needs only the articles a story cites, and only what it shows of
  // them: a day collects far more than its stories use.
  const cited = new Set(stories.flatMap((story) => story.article_ids));
  const articles = (collected ?? [])
    .filter((article) => cited.has(article.id))
    .map(({ id, title, url, publisher }) => ({ id, title, url, publisher }));
  return { stories, articles, histories, thought };
}

/** One day in one language: its thoughts, and every topic's stories. */
export async function loadDay(
  read: Read,
  day: string,
  locale: Locale
): Promise<Day> {
  // none when they were not written
  const file = await read<DayFile>(`${day}/${locale}/day.json`);
  const topics = await Promise.all(
    TOPICS.map((topic) =>
      loadTopic(read, day, locale, topic, file?.topic_thoughts?.[topic] ?? null)
    )
  );
  return {
    thoughts: file?.thoughts ?? [],
    topics: Object.fromEntries(
      TOPICS.map((topic, i) => [topic, topics[i]])
    ) as Record<Topic, TopicDay>,
  };
}
