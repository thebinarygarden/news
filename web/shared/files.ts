// The shape of every file the news job writes, and of what the server hands
// the page. The file shapes are a contract with the job (`files.py` there):
// change both in one commit. No imports: the server and the page both read this.

export const locales = ['en', 'es'] as const;
export type Locale = (typeof locales)[number];

export const isLocale = (value: unknown): value is Locale =>
  locales.includes(value as Locale);

export const TOPICS = [
  'world',
  'business',
  'technology',
  'science',
  'health',
  'sports',
  'entertainment',
] as const;
export type Topic = (typeof TOPICS)[number];

export const isTopic = (value: unknown): value is Topic =>
  TOPICS.includes(value as Topic);

export interface Story {
  headline: string;
  summary: string;
  /** every topic it belongs to; it is shown in each */
  topics: Topic[];
  /** one of the day's most important stories, whatever its topic */
  top: boolean;
  article_ids: string[];
  /** the first story of the thread this one belongs to: `<date>/<number>` */
  thread: string;
  /** the story this one continues, on an earlier day */
  previous: string | null;
}

/** `<date>/<language>/stories.json`: the day's stories, each once. */
export interface StoriesFile {
  status: 'published' | 'skipped';
  stories: Story[];
  /** what the Claude calls that made this file cost, in US dollars; absent on older days */
  cost?: number;
}

export interface Note {
  text: string;
  /** the number of the story it is about, in the same day's stories */
  story: number;
}

/** `<date>/<language>/day.json`: written once the day's stories are saved. */
export interface DayFile {
  /** one for each topic with stories */
  observations: Partial<Record<Topic, string>>;
  notes: Note[];
  /** what the Claude call that made this file cost, in US dollars; absent on older days */
  cost?: number;
}

export interface Article {
  id: string;
  title: string;
  url: string;
  publisher: string;
}

/** An earlier story in a thread. */
export interface Earlier {
  date: string;
  number: string;
  /** the topic a link to it opens: its first */
  topic: Topic;
  headline: string;
}

/** A story as the page gets it. */
export interface DayStory extends Story {
  /** its place in the day's file, which names it: `?story=` */
  number: number;
  /** the earlier stories of its thread, newest first */
  history: Earlier[];
}

/** Everything the page shows for one day in one language. */
export interface Day {
  stories: DayStory[];
  /** the articles the stories cite */
  articles: Article[];
  observations: Partial<Record<Topic, string>>;
  notes: Note[];
  /** what the day cost to make, in US dollars; null when its files do not say */
  cost: number | null;
}
