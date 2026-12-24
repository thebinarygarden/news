import { EmptyState, Note, Timeline } from '@binarygarden/flora/ui';
import type {
  Article,
  DayStory,
  Locale,
  Note as StoryNote,
  Topic,
} from '../../shared/files.ts';
import { newsAddress, type View } from '../address.ts';
import type { Dict } from '../i18n/index.tsx';
import { shortDate } from '../short-date.ts';
import { DayLink } from './day-link.tsx';
import { Sources } from './sources.tsx';

/** A topic's day: its observation, then its stories, top stories first. */
export function Stories({
  stories,
  articles,
  observation,
  notes,
  topic,
  day,
  latest,
  locale,
  labels: n,
  open,
}: {
  /** the day's stories in this topic, in the order to show them */
  stories: DayStory[];
  articles: Article[];
  /** what the topic's stories show; null when none was written */
  observation: string | null;
  /** notes on single stories, from the whole day */
  notes: StoryNote[];
  topic: Topic;
  day: string;
  /** the day shown is the latest, so its own entry on a timeline says "today" */
  latest: boolean;
  locale: Locale;
  labels: Dict['news'];
  open: (day: string, view: View) => void;
}) {
  if (stories.length === 0) return <EmptyState>{n.skipped}</EmptyState>;
  const byId = new Map(articles.map((article) => [article.id, article]));
  return (
    <>
      {observation && <p className="news-thought">{observation}</p>}
      <ol className="news-stories">
        {stories.map((story) => (
          <li
            key={story.number}
            id={`story-${story.number}`}
            className="news-story"
          >
            <h2>
              <a
                href={newsAddress(day, {
                  topic,
                  story: String(story.number),
                  lang: locale,
                })}
                data-topic={topic}
                data-story={story.number}
              >
                {story.headline}
              </a>
            </h2>
            {(story.top || story.topics.length > 1) && (
              // whether it is a top story, and the topics it is in; each topic
              // opens that topic at this story
              <p className="news-meta">
                {story.top && <strong className="news-top">{n.top}</strong>}
                {story.topics.length > 1 &&
                  story.topics.map((other) => (
                    <a
                      key={other}
                      href={newsAddress(day, {
                        topic: other,
                        story: String(story.number),
                        lang: locale,
                      })}
                      data-topic={other}
                      data-story={story.number}
                      aria-current={other === topic ? 'page' : undefined}
                    >
                      {n.topics[other]}
                    </a>
                  ))}
              </p>
            )}
            {story.history.length > 0 ? (
              // a continuing story: today's summary heads its timeline
              <Timeline
                className="news-earlier"
                items={[
                  {
                    label: latest ? n.today : shortDate(day, locale),
                    content: <p>{story.summary}</p>,
                  },
                  ...story.history.map((earlier) => ({
                    label: shortDate(earlier.date, locale),
                    content: (
                      <DayLink
                        day={earlier.date}
                        view={{
                          topic: earlier.topic,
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
            {notes
              .filter((note) => note.story === story.number)
              .map((note) => (
                <Note key={note.text} label={n.note}>
                  {note.text}
                </Note>
              ))}
            <Sources
              articles={story.article_ids.flatMap((id) => byId.get(id) ?? [])}
              label={n.sources}
            />
          </li>
        ))}
      </ol>
    </>
  );
}
