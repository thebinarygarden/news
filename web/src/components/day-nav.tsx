import { Button } from '@binarygarden/flora/form';
import { IconArrow } from '@binarygarden/flora/icons';
import type { Locale } from '../../shared/files.ts';
import { newsAddress, type View } from '../address.ts';
import { shortDate } from '../short-date.ts';
import { DayLink } from './day-link.tsx';

const dollars = new Intl.NumberFormat(undefined, {
  style: 'currency',
  currency: 'USD',
});

/**
 * The day on screen between the days either side, each with what it cost to
 * make when costs are shown, and a way back to the latest. `days` is newest
 * first.
 */
export function DayNav({
  day,
  days,
  view,
  locale,
  today,
  costs,
  loading,
  open,
}: {
  day: string;
  days: string[];
  view: View;
  locale: Locale;
  /** the label of the button back to the latest day */
  today: string;
  /** what each day cost to make, in US dollars; empty while costs are hidden */
  costs: Partial<Record<string, number | null>>;
  /** the day on screen is still loading */
  loading: boolean;
  open: (day: string, view: View) => void;
}) {
  const at = days.indexOf(day);
  const older = days[at + 1];
  const newer = days[at - 1];
  const latest = days[0];
  /** A day's date, with its cost as a caption under it. */
  const dated = (of: string) => {
    const cost = costs[of];
    return (
      <span className="news-day">
        {shortDate(of, locale)}
        {typeof cost === 'number' && (
          <span className="news-cost">{dollars.format(cost)}</span>
        )}
      </span>
    );
  };
  return (
    <nav className="news-days" data-loading={loading || undefined}>
      {older && (
        <DayLink day={older} view={view} open={open}>
          <IconArrow orientation="left" size={14} />
          {dated(older)}
        </DayLink>
      )}
      <span aria-current="date">{dated(day)}</span>
      {newer && (
        <DayLink day={newer} view={view} open={open}>
          {dated(newer)}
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
