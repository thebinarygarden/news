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

/** The small controls in the header. */
export function SiteActions() {
  const { locale, t, setLocale } = useLocale();
  return (
    <>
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
export function SiteNav() {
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
      actions={<SiteActions />}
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
