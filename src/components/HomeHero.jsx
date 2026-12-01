import { useMemo } from 'react';
import { ArrowRight } from 'lucide-react';
import ThemeLink from '../theme/ThemeLink.jsx';
import { useI18n } from '../i18n/I18nContext.jsx';
import heroDesktop from '../assets/backgrounds/home-hero.webp';
import heroDesktop1000 from '../assets/backgrounds/home-hero-1000.webp';
import heroMobile from '../assets/backgrounds/home-hero-mobile.webp';

/**
 * Bannière d'accueil sur le visuel Jodhur (fond ivoire en haut, bande vert olive et papier déchiré en bas,
 * produits à droite). Textes = ceux de l'administration (1re diapositive d'Admin → Visuels marketing, sinon
 * section « hero » du thème) : titre sur la zone ivoire, phrase + boutons sur la bande verte, à gauche.
 * Ordinateur (≥ 900 px) : visuel TOUJOURS entier (jamais coupé), ancré à droite, bannière de 640 px au plus ;
 * à gauche, le fond (ivoire, vert, papier déchiré) est prolongé par une bande du bord gauche du visuel, en miroir.
 * Le texte suit la limite ivoire / vert (62,5 % de la hauteur) et s'arrête avant les produits.
 * Téléphone (< 600 px) : visuel portrait dédié ; tablette (600–899 px) : visuel paysage pleine largeur. Dans les deux cas,
 * texte sur l'ivoire, et le haut vide du visuel remonte sous le texte en fondu (une seule composition).
 */
export default function HomeHero({ slide = null, section = null }) {
  const { t, tc, lang } = useI18n();

  const copy = useMemo(() => {
    if (slide) {
      const pick = (v) => (lang === 'ar' && v?.ar ? v.ar : tc(v?.fr || ''));
      return { eyebrow: pick(slide.eyebrow), heading: pick(slide.title), text: pick(slide.text), buttonLabel: pick(slide.buttonLabel), buttonLink: slide.buttonLink };
    }
    const s = section?.settings || {};
    return { eyebrow: tc(s.eyebrow), heading: tc(s.heading), text: tc(s.text), buttonLabel: tc(s.buttonLabel), buttonLink: s.buttonLink };
  }, [slide, section, lang, tc]);

  // Lien du bouton : celui de l'administration, sauf l'ancienne ancre de la page (« #collection ») → boutique.
  const mainLink = copy.buttonLink && !copy.buttonLink.startsWith('#') ? copy.buttonLink : '/produits';

  return (
    <section className="home-hero" aria-labelledby="home-hero-title">
      <div className="home-hero__frame">
        <div className="home-hero__media">
          <picture>
            <source media="(min-width: 600px)" srcSet={`${heroDesktop1000} 1000w, ${heroDesktop} 1672w`} sizes="(min-width: 1440px) 1140px, (min-width: 900px) 80vw, 100vw" width="1672" height="941" />
            <img src={heroMobile} width="900" height="1125" alt={t('home.heroAlt')} fetchpriority="high" decoding="async" />
          </picture>
        </div>
        <div className="home-hero__layout container">
          <div className="home-hero__top">
            {copy.eyebrow && <p className="home-hero__eyebrow">{copy.eyebrow}</p>}
            <h1 className="home-hero__title" id="home-hero-title">{copy.heading}</h1>
          </div>
          <div className="home-hero__bottom">
            {copy.text && <p className="home-hero__text">{copy.text}</p>}
            <div className="home-hero__actions">
              <ThemeLink to={mainLink} className="home-hero__cta">
                {copy.buttonLabel || t('home.shopAll')} <ArrowRight size={17} aria-hidden="true" className="home-hero__arrow" />
              </ThemeLink>
              <a href="#categories" className="home-hero__secondary">{t('home.byCategory')}</a>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
