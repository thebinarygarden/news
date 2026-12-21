import { EmptyState, Note, Timeline } from '@binarygarden/flora/ui';
import type {
  Locale,
  Thought,
  Topic,
  TopicDay,
} from '../../shared/files.ts';
import { newsAddress, type View } from '../address.ts';
import type { Dict } from '../i18n/index.tsx';
import { shortDate } from '../short-date.ts';
import { DayLink } from './day-link.tsx';
import { Sources } from './sources.tsx';

/** A topic's day: its thought, then its stories with their articles and earlier days. */
export function Stories({
  stories,
  articles,
  histories,
  thought,
  topic,
  day,
  latest,
  thoughts,
  locale,
  labels: n,
  open,
}: TopicDay & {
  topic: Topic;
  day: string;
  /** the day shown is the latest, so its own entry on a timeline says "today" */
  latest: boolean;
  thoughts: Thought[];
  locale: Locale;
  labels: Dict['news'];
  open: (day: string, view: View) => void;
}) {
  if (stories.length === 0) return <EmptyState>{n.skipped}</EmptyState>;
  const byId = new Map(articles.map((article) => [article.id, article]));
  return (
    <>
      {/* what the topic's day adds up to, before its stories */}
      {thought && <p className="news-thought">{thought}</p>}
      <ol className="news-stories">
      {stories.map((story, i) => (
        <li key={i} id={`story-${i + 1}`} className="news-story">
          <h2>
            <a
              href={newsAddress(day, {
                topic,
                story: String(i + 1),
                lang: locale,
              })}
              data-topic={topic}
              data-story={i + 1}
            >
              {story.headline}
            </a>
          </h2>
          {(histories[i] ?? []).length > 0 ? (
            // a continuing story: today's summary heads its timeline
            <Timeline
              className="news-earlier"
              items={[
                {
                  label: latest ? n.today : shortDate(day, locale),
                  content: <p>{story.summary}</p>,
                },
                ...(histories[i] ?? []).map((earlier) => ({
                  label: shortDate(earlier.date, locale),
                  content: (
                    <DayLink
                      day={earlier.date}
                      view={{
                        topic: earlier.topic as Topic,
                        story: earlier.number,
                        lang: locale,
                      }}
                      open={open}
                    >
                      {earlier.headline}
                    </DayLink>
                  ),
                })),
              ]}
            />
          ) : (
            <p>{story.summary}</p>
          )}
          <Sources
            articles={story.article_ids.flatMap((id) => byId.get(id) ?? [])}
          />
          {thoughts
            .filter(
              (thought) =>
                thought.stories.length === 1 &&
                thought.stories[0] === `${topic}/${i + 1}`
            )
            .map((thought) => (
              <Note key={thought.text} label={n.note}>
                {thought.text}
              </Note>
            ))}
        </li>
      ))}
    </ol>
    </>
  );
}
