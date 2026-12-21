import type { ReactNode } from 'react';
import { newsAddress, type View } from '../address.ts';

/** A link to another day, opened without loading the page again. */
export function DayLink({
  day,
  view,
  open,
  children,
}: {
  day: string;
  view: View;
  open: (day: string, view: View) => void;
  children: ReactNode;
}) {
  return (
    <a
      href={newsAddress(day, view)}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey) return;
        event.preventDefault();
        open(day, view);
      }}
    >
      {children}
    </a>
  );
}
