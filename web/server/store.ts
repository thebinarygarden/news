import { Storage } from '@google-cloud/storage';

// The bucket the news job writes. Read as `bg-news-runtime` in production and
// with your own Google sign-in locally (`gcloud auth application-default login`).
const bucket = new Storage().bucket('binarygarden-news');

// the job dates a briefing in this timezone, and only rewrites a file on
// the day it is for. So a file from an earlier day never changes again.
const today = () =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' }).format(
    new Date()
  );
const kept = new Map<string, unknown>();

/** A file's JSON, or null when it was not written. */
export async function read<T>(path: string): Promise<T | null> {
  if (kept.has(path)) return kept.get(path) as T;
  const [exists] = await bucket.file(path).exists();
  if (!exists) return null;
  const [bytes] = await bucket.file(path).download();
  const data = JSON.parse(bytes.toString()) as T;
  if (path.slice(0, 10) < today()) kept.set(path, data);
  return data;
}

/** The days that have a briefing, newest first. */
export async function listDays(): Promise<string[]> {
  const [, , response] = await bucket.getFiles({
    delimiter: '/',
    autoPaginate: false,
  });
  // With a delimiter the days come back as folder prefixes: `2026-12-16/`.
  const { data } = response as { data: { prefixes?: string[] } };
  return (data.prefixes ?? [])
    .map((prefix) => prefix.slice(0, -1))
    .sort()
    .reverse();
}
