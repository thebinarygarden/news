import { createContext, useContext, useEffect, useState } from 'react';
import { isLocale, locales, type Locale } from '../../shared/files.ts';
import en from './en.json';
import es from './es.json';

// The convention every garden app follows is in flora/docs/I18N.md.

export { locales, type Locale };
export type Dict = typeof en;

// Typed against English, so a key missing from es.json fails the build.
const dictionaries: Record<Locale, Dict> = { en, es };

const KEY = 'news:locale';

function initial(): Locale {
  try {
    const saved = localStorage.getItem(KEY);
    if (isLocale(saved)) return saved;
  } catch {
    // Private windows can refuse storage; fall back to the browser language.
  }
  return navigator.languages.map((l) => l.slice(0, 2)).find(isLocale) ?? 'en';
}

const Ctx = createContext<{
  locale: Locale;
  t: Dict;
  setLocale: (l: string) => void;
}>({ locale: 'en', t: en, setLocale: () => {} });

export function LocaleProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocale] = useState(initial);
  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  const pick = (l: string) => {
    if (!isLocale(l)) return;
    setLocale(l);
    try {
      localStorage.setItem(KEY, l);
    } catch {
      // The choice still holds until the page reloads.
    }
  };
  return (
    <Ctx.Provider value={{ locale, t: dictionaries[locale], setLocale: pick }}>
      {children}
    </Ctx.Provider>
  );
}

export const useLocale = () => useContext(Ctx);

/** Fills `{name}` placeholders: format('since {date}', { date }) */
export const format = (s: string, vars: Record<string, string | number>) =>
  s.replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? `{${k}}`));
