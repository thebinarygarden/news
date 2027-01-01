import { useState } from 'react';
import { Button } from '@binarygarden/flora/form';
import { Timeline } from '@binarygarden/flora/ui';
import type { DayStory, Locale } from '../../shared/files.ts';
import type { View } from '../address.ts';
import type { Dict } from '../i18n/index.tsx';
import { shortDate } from '../short-date.ts';
import { DayLink } from './day-link.tsx';

/** How many days of a continuing story show before "more" is pressed. */
const SHOWN = 3;

/**
 * A continuing story as a timeline: today's summary, then the headline of each
 * earlier day, newest first. A long one shows its last three days until opened.
 */
export function Earlier({
  story,
  label,
  locale,
  labels: n,
  open,
}: {
  story: DayStory;
  /** the label of the story's own day */
  label: string;
  locale: Locale;
  labels: Dict['news'];
  open: (day: string, view: View) => void;
}) {
  const [all, setAll] = useState(false);
  const long = story.history.length + 1 > SHOWN;
  const history = all ? story.history : story.history.slice(0, SHOWN - 1);
  return (
    <>
      <Timeline
        className="news-earlier"
        items={[
          { label, content: <p>{story.summary}</p> },
          ...history.map((earlier) => ({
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
      {long && (
        <Button
          className="news-earlier-more"
          variant="ghost"
          size="sm"
          aria-expanded={all}
          onClick={() => setAll(!all)}
        >
          {all ? n.less : n.more}
        </Button>
      )}
    </>
  );
}
