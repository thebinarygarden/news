import { Button } from '@binarygarden/flora/form';
import { IconArrow } from '@binarygarden/flora/icons';
import type { Locale } from '../../shared/files.ts';
import { newsAddress, type View } from '../address.ts';
import { shortDate } from '../short-date.ts';
import { DayLink } from './day-link.tsx';

/**
 * The day on screen between the days either side, and a way back to the
 * latest. `days` is newest first.
 */
export function DayNav({
  day,
  days,
  view,
  locale,
  today,
  loading,
  open,
}: {
  day: string;
  days: string[];
  view: View;
  locale: Locale;
  /** the label of the button back to the latest day */
  today: string;
  /** the day on screen is still loading */
  loading: boolean;
  open: (day: string, view: View) => void;
}) {
  const at = days.indexOf(day);
  const older = days[at + 1];
  const newer = days[at - 1];
  const latest = days[0];
  return (
    <nav className="news-days" data-loading={loading || undefined}>
      {older && (
        <DayLink day={older} view={view} open={open}>
          <IconArrow orientation="left" size={14} />
          {shortDate(older, locale)}
        </DayLink>
      )}
      <span aria-current="date">{shortDate(day, locale)}</span>
      {newer && (
        <DayLink day={newer} view={view} open={open}>
          {shortDate(newer, locale)}
          <IconArrow orientation="right" size={14} />
        </DayLink>
      )}
      {latest && day !== latest && (
        <Button
          variant="secondary"
          size="sm"
          href={newsAddress(latest, view)}
          onClick={(event) => {
            if (event.metaKey || event.ctrlKey || event.shiftKey) return;
            event.preventDefault();
            open(latest, view);
          }}
        >
          {today}
        </Button>
      )}
    </nav>
  );
}
