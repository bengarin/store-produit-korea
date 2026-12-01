import { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BadgeCheck, HandCoins, Truck } from 'lucide-react';
import ProductImage from './ProductImage.jsx';
import ThemeLink from '../theme/ThemeLink.jsx';
import { useCatalog } from '../context/CatalogContext.jsx';
import { useI18n } from '../i18n/I18nContext.jsx';
import { formatPrice } from '../utils/currency.js';
import { productStatus } from '../utils/variants.js';

/**
 * Bannière d'accueil : textes à gauche (ceux de l'administration : 1re diapositive d'Admin → Visuels marketing,
 * sinon section « hero » du thème), et à droite 3 VRAIES photos de produits du catalogue (photo principale,
 * jamais retouchée ni recadrée : cadres carrés comme les photos). Chaque photo mène à sa fiche, avec nom et prix.
 * Produits choisis automatiquement : en stock, avec photo, de 3 catégories différentes (les plus fournies).
 */
/** 3 produits de la bannière : en stock, avec photo, de 3 catégories différentes (les plus fournies d'abord). */
export function heroPicks(products, categories, inCategory) {
  const ok = products.filter((p) => productStatus(p) === 'available' && p.cardImage?.src);
  const ranked = categories
    .map((c) => ({ c, list: ok.filter((p) => inCategory(p, c.id)) }))
    .filter((x) => x.list.length)
    .sort((a, b) => b.list.length - a.list.length);
  const chosen = [];
  ranked.forEach(({ list }) => {
    if (chosen.length >= 3) return;
    const p = list.find((x) => !chosen.includes(x));
    if (p) chosen.push(p);
  });
  ok.forEach((p) => { if (chosen.length < 3 && !chosen.includes(p)) chosen.push(p); });
  return chosen;
}

export default function HomeHero({ slide = null, section = null }) {
  const { products, categories, inCategory } = useCatalog();
  const { t, tc, lang } = useI18n();

  const copy = useMemo(() => {
    if (slide) {
      const pick = (v) => (lang === 'ar' && v?.ar ? v.ar : tc(v?.fr || ''));
      return { eyebrow: pick(slide.eyebrow), heading: pick(slide.title), text: pick(slide.text), buttonLabel: pick(slide.buttonLabel), buttonLink: slide.buttonLink };
    }
    const s = section?.settings || {};
    return { eyebrow: tc(s.eyebrow), heading: tc(s.heading), text: tc(s.text), buttonLabel: tc(s.buttonLabel), buttonLink: s.buttonLink };
  }, [slide, section, lang, tc]);

  const picks = useMemo(() => heroPicks(products, categories, inCategory), [products, categories, inCategory]);

  // Lien du bouton : celui de l'administration, sauf l'ancienne ancre de la page (« #collection ») → boutique.
  const mainLink = copy.buttonLink && !copy.buttonLink.startsWith('#') ? copy.buttonLink : '/produits';

  return (
    <section className="home-hero" aria-labelledby="home-hero-title">
      <div className="container home-hero__inner">
        <div className="home-hero__copy">
          {copy.eyebrow && <p className="home-hero__eyebrow">{copy.eyebrow}</p>}
          <h1 className="home-hero__title" id="home-hero-title">{copy.heading}</h1>
          {copy.text && <p className="home-hero__text">{copy.text}</p>}
          <div className="home-hero__actions">
            <ThemeLink to={mainLink} className="btn btn--primary btn--lg">
              {copy.buttonLabel || t('home.shopAll')} <ArrowRight size={17} aria-hidden="true" className="home-hero__arrow" />
            </ThemeLink>
            <a href="#categories" className="home-hero__secondary">{t('home.byCategory')}</a>
          </div>
          <ul className="home-hero__trust">
            <li><HandCoins size={18} aria-hidden="true" />{t('trust.cod.title')}</li>
            <li><Truck size={18} aria-hidden="true" />{t('trust.delivery.title')}</li>
            <li><BadgeCheck size={18} aria-hidden="true" />{t('trust.authentic.title')}</li>
          </ul>
        </div>
        {picks.length === 3 && (
          <div className="home-hero__visual">
            {picks.map((p, i) => (
              <Link key={p.id} to={`/produits/${p.id}`} className={`home-hero__tile home-hero__tile--${i + 1}`}>
                <ProductImage image={p.cardImage} eager={i === 0} sizes={i === 0 ? '(min-width: 1000px) 420px, 62vw' : '(min-width: 1000px) 210px, 31vw'} />
                <span className="home-hero__label">
                  <span className="home-hero__name" dir="auto">{p.displayName}</span>
                  <span className="home-hero__price">{formatPrice(p.price)}</span>
                </span>
              </Link>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
