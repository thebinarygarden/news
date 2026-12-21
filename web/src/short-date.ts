import type { Locale } from '../shared/files.ts';

/** `2026-12-16` as `dec 16`, in the reader's language. */
export const shortDate = (date: string, locale: Locale) =>
  new Intl.DateTimeFormat(locale, {
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  })
    .format(new Date(date))
    .toLowerCase();
