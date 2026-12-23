import { expect, test } from 'vitest';
import { newsAddress, readAddress } from '../src/address.ts';

test('an address round-trips the day, topic, story and language', () => {
  const address = newsAddress('2026-12-16', {
    topic: 'health',
    story: '3',
    lang: 'en',
  });
  expect(address).toBe('/2026-12-16?topic=health&story=3&lang=en');
  const [pathname = '', search = ''] = address.split('?');
  expect(readAddress({ pathname, search: `?${search}` })).toEqual({
    day: '2026-12-16',
    topic: 'health',
    story: '3',
    lang: 'en',
  });
});

test('the bare address asks for the latest day and world', () => {
  expect(readAddress({ pathname: '/', search: '' })).toEqual({
    day: undefined,
    topic: 'world',
    story: undefined,
    lang: undefined,
  });
});

test('a link to the old top stories tab opens world', () => {
  expect(readAddress({ pathname: '/2026-12-16', search: '?topic=general&story=2' }).topic).toBe(
    'world'
  );
});
