import { SiteHeader, LocaleToggleButton } from '@binarygarden/flora/navigation';
import { BGFooter } from '@binarygarden/flora/bg';
import { IconButton } from '@binarygarden/flora/form';
import { ThemeToggleButton } from '@binarygarden/flora/theme';
import { IconBGLogo, IconGithub } from '@binarygarden/flora/icons';
import { locales, useLocale } from '../i18n/index.tsx';

const TRUNK = 'https://binarygarden.com';
const SOURCE = 'https://github.com/thebinarygarden/news';

// Each language is named in itself, so it reads the same in every locale.
const names = { en: 'english', es: 'español' };

/** Whether each day's cost is shown, and the way to change it. */
export interface Costs {
  shown: boolean;
  show: (shown: boolean) => void;
}

/** The small controls in the header. */
export function SiteActions({ costs }: { costs: Costs }) {
  const { locale, t, setLocale } = useLocale();
  return (
    <>
      <IconButton
        label={t.cost}
        variant={costs.shown ? 'outline' : 'ghost'}
        aria-pressed={costs.shown}
        onClick={() => costs.show(!costs.shown)}
      >
        $
      </IconButton>
      <LocaleToggleButton
        locales={locales.map((value) => ({ value, label: names[value] }))}
        value={locale}
        onChange={setLocale}
        label={t.language}
      />
      <ThemeToggleButton labels={t.flora.theme} />
      <IconButton label={t.source} href={SOURCE}>
        <IconGithub size={18} />
      </IconButton>
    </>
  );
}

/** The brand leads back to the trunk. */
export function SiteNav({ costs }: { costs: Costs }) {
  const { t } = useLocale();
  return (
    <SiteHeader
      brand={
        <>
          <IconBGLogo size={24} />
          <span className="fl-header-brand-name">news</span>
        </>
      }
      brandHref={TRUNK}
      labels={t.flora.header}
      actions={<SiteActions costs={costs} />}
    />
  );
}

export function SiteFoot() {
  const { t } = useLocale();
  return (
    <BGFooter
      brand={<IconBGLogo size={28} />}
      links={[
        { label: t.nav.github, href: 'https://github.com/thebinarygarden' },
        { label: t.nav.privacy, href: `${TRUNK}/privacy` },
        { label: t.nav.terms, href: `${TRUNK}/terms` },
      ]}
      legal={t.nav.legal}
    />
  );
}
