import type { Topic } from '../shared/files.ts';

/** What of a day's briefing is on screen. */
export interface View {
  topic: Topic;
  /** the number of the story scrolled to */
  story?: string;
  lang: string;
}

/**
 * The address of a day's briefing: the day is the page, and the query says how
 * it is being read. `/2026-12-16?topic=health&story=3&lang=en`
 */
export const newsAddress = (day: string, { topic, story, lang }: View) =>
  `/${day}?${new URLSearchParams({
    topic,
    ...(story && { story }),
    lang,
  })}`;

/** What an address asks for, unchecked. No day means the latest. */
export interface Asked {
  day?: string;
  topic: string;
  story?: string;
  lang?: string;
}

export function readAddress({
  pathname,
  search,
}: {
  pathname: string;
  search: string;
}): Asked {
  const query = new URLSearchParams(search);
  return {
    day: pathname.replace(/^\/|\/$/g, '') || undefined,
    // `general` was the top stories tab; its links now open world.
    topic: (query.get('topic') ?? 'world').replace(/^general$/, 'world'),
    story: query.get('story') ?? undefined,
    lang: query.get('lang') ?? undefined,
  };
}
