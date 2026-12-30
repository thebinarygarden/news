import { useEffect, useState } from 'react';
import { EmptyState } from '@binarygarden/flora/ui';
import { TOPICS, isTopic, type Day, type Topic } from '../shared/files.ts';
import { newsAddress, readAddress, type View } from './address.ts';
import { DayNav } from './components/day-nav.tsx';
import { SiteFoot, SiteNav } from './components/site-chrome.tsx';
import { Stories } from './components/stories.tsx';
import { Topics } from './components/topics.tsx';
import { useLocale } from './i18n/index.tsx';

// Every answer asked for in this visit, kept: a day already read, or loaded
// ahead, opens at once. A failed request is forgotten, so it can be asked again.
const COSTS = 'news:costs';
const asking = new Map<string, Promise<unknown>>();
const answered = new Map<string, unknown>();

function load(url: string) {
  let answer = asking.get(url);
  if (!answer) {
    answer = fetch(url)
      .then((response) => {
        if (!response.ok) throw new Error(String(response.status));
        return response.json();
      })
      .then(
        (data) => {
          answered.set(url, data);
          return data;
        },
        (error) => {
          asking.delete(url);
          throw error;
        }
      );
    asking.set(url, answer);
  }
  return answer;
}

/**
 * What the server answered for `url`. Until a new url's answer arrives, the
 * last one stays on screen, so the page never empties between days; `current`
 * says whether what is shown is the answer for `url`.
 */
function useJson<T>(url: string | null): {
  data?: T;
  failed?: boolean;
  current: boolean;
} {
  const [answer, setAnswer] = useState<{
    url: string;
    data?: T;
    failed?: boolean;
  }>();
  useEffect(() => {
    if (!url) return;
    let current = true;
    load(url).then(
      (data) => current && setAnswer({ url, data: data as T }),
      () => current && setAnswer({ url, failed: true })
    );
    return () => {
      current = false;
    };
  }, [url]);
  if (url && answered.has(url)) {
    return { data: answered.get(url) as T, current: true };
  }
  if (answer?.url === url) return { ...answer, current: true };
  return { data: answer?.data, current: false };
}

/**
 * The page: one day's briefing, the latest when the address names no day. The
 * query says which topic and story are on screen. Its `lang` only mirrors the
 * reader's language, so a link made in another language is sent to theirs.
 */
export function App() {
  const { locale, t } = useLocale();
  const n = t.news;
  const [asked, setAsked] = useState(() => readAddress(window.location));
  useEffect(() => {
    const back = () => setAsked(readAddress(window.location));
    window.addEventListener('popstate', back);
    return () => window.removeEventListener('popstate', back);
  }, []);

  const days = useJson<string[]>('/api/days');
  const day = asked.day ?? days.data?.[0];
  const at = day && days.data ? days.data.indexOf(day) : -1;
  const topic = isTopic(asked.topic) ? asked.topic : undefined;
  const missing = (asked.day !== undefined && at < 0) || !topic;
  const briefing = useJson<Day>(
    days.data && day && !missing ? `/api/days/${day}?lang=${locale}` : null
  );

  /** Shows a day, topic and story, and puts them in the address. */
  const go = (to: string, view: View, how: 'push' | 'replace') => {
    window.history[`${how}State`](null, '', newsAddress(to, view));
    setAsked(readAddress(window.location));
  };
  /** Another day opens from the top, unless it opens at a story. */
  const open = (to: string, view: View) => {
    go(to, view, 'push');
    if (!view.story) window.scrollTo(0, 0);
  };

  useEffect(() => {
    if (asked.day && topic && asked.lang !== undefined && asked.lang !== locale) {
      go(asked.day, { topic, story: asked.story, lang: locale }, 'replace');
    }
  });

  const older = days.data?.[at + 1];
  const newer = days.data?.[at - 1];

  // Once a day is on screen, the days either side load in the background, so
  // stepping to them shows them at once.
  const near = (to?: string) =>
    briefing.current && to ? `/api/days/${to}?lang=${locale}` : null;
  const before = useJson<Day>(near(older));
  const after = useJson<Day>(near(newer));

  // Whether each day's cost is shown is the reader's choice, kept between visits.
  const [costly, setCostly] = useState(() => {
    try {
      return localStorage.getItem(COSTS) === 'shown';
    } catch {
      return false; // a private window can refuse storage
    }
  });
  const costs = {
    shown: costly,
    show: (shown: boolean) => {
      setCostly(shown);
      try {
        localStorage.setItem(COSTS, shown ? 'shown' : 'hidden');
      } catch {
        // The choice still holds until the page reloads.
      }
    },
  };

  return (
    <>
      <SiteNav costs={costs} />
      <main>
        <section className="news">
          {days.failed || briefing.failed ? (
            <EmptyState>{n.error}</EmptyState>
          ) : !days.data ? (
            <EmptyState>{n.loading}</EmptyState>
          ) : !day ? (
            <EmptyState>{n.none}</EmptyState>
          ) : missing || !topic ? (
            <EmptyState>{n.missing}</EmptyState>
          ) : (
            <>
              <DayNav
                day={day}
                days={days.data}
                view={{ topic, lang: locale }}
                locale={locale}
                today={n.today}
                costs={
                  costly
                    ? {
                        [day]: briefing.current ? briefing.data?.cost : null,
                        ...(older && { [older]: before.current ? before.data?.cost : null }),
                        ...(newer && { [newer]: after.current ? after.data?.cost : null }),
                      }
                    : {}
                }
                loading={!briefing.current}
                open={open}
              />
              {!briefing.data && <EmptyState>{n.loading}</EmptyState>}
              {briefing.data && (
                <Topics
                  // the last day stays on screen, dimmed, until the next arrives
                  busy={!briefing.current}
                  topic={topic}
                  story={briefing.current ? asked.story : undefined}
                  show={(to, story) =>
                    go(day, { topic: to, story, lang: locale }, 'replace')
                  }
                  topics={TOPICS.map((id: Topic) => ({
                    id,
                    label: n.topics[id],
                    stories: (
                      <Stories
                        // the topic's stories, top stories first, otherwise in the day's order
                        stories={briefing
                          .data!.stories.filter((story) => story.topics.includes(id))
                          .sort((a, b) => Number(b.top) - Number(a.top))}
                        articles={briefing.data!.articles}
                        observation={briefing.data!.observations[id] ?? null}
                        notes={briefing.data!.notes}
                        topic={id}
                        day={day}
                        latest={day === days.data?.[0]}
                        locale={locale}
                        labels={n}
                        open={open}
                      />
                    ),
                  }))}
                />
              )}
            </>
          )}
        </section>
      </main>
      <SiteFoot />
    </>
  );
}
