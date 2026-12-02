import { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight } from 'lucide-react';
import ProductImage from './ProductImage.jsx';
import { useCatalog } from '../context/CatalogContext.jsx';
import { useI18n } from '../i18n/I18nContext.jsx';
import { productStatus } from '../utils/variants.js';

const MAX_TILES = 8;

/**
 * Accueil — « Explorer par catégorie » : catégories principales qui ont des produits en ligne (les plus fournies
 * d'abord), chacune illustrée par la VRAIE photo d'un de ses produits en stock, avec le nombre de
 * produits (une photo différente par catégorie). Lien = catalogue filtré sur la catégorie.
 * 4 colonnes sur ordinateur, rangée qui glisse sur mobile.
 */
export default function HomeCategories() {
  const { products, categories, inCategory } = useCatalog();
  const { t, tc } = useI18n();

  const tiles = useMemo(() => {
    const used = new Set();
    return categories
      .map((c) => ({ c, list: products.filter((p) => inCategory(p, c.id)) }))
      .sort((a, b) => b.list.length - a.list.length)
      .map(({ c, list }) => {
        const withPhoto = list.filter((p) => p.cardImage?.src);
        const photo = withPhoto.find((p) => productStatus(p) === 'available' && !used.has(p.id))
          || withPhoto.find((p) => !used.has(p.id));
        if (photo) used.add(photo.id);
        return { c, count: list.length, photo };
      })
      .filter((x) => x.count > 0 && x.photo)
      .slice(0, MAX_TILES);
  }, [products, categories, inCategory]);

  if (tiles.length < 2) return null;
  return (
    <section className="home-cats" id="categories" aria-labelledby="home-cats-title">
      <div className="container">
        <header className="home-head">
          <div>
            <p className="home-head__eyebrow">{t('home.catsEyebrow')}</p>
            <h2 className="home-head__title" id="home-cats-title">{t('home.catsTitle')}</h2>
          </div>
          <Link to="/produits" className="home-head__link">{t('home.shopAll')} <ArrowRight size={16} aria-hidden="true" /></Link>
        </header>
        <ul className="home-cats__list">
          {tiles.map(({ c, count, photo }) => (
            <li key={c.id}>
              <Link to={`/produits?categorie=${encodeURIComponent(c.id)}`} className="home-cats__tile">
                <ProductImage image={photo.cardImage} sizes="(min-width: 1000px) 300px, (min-width: 700px) 30vw, 46vw" />
                <span className="home-cats__body">
                  <span className="home-cats__text">
                    <span className="home-cats__name">{tc(c.label)}</span>
                    <span className="home-cats__count">{t('grid.count', { count })}</span>
                  </span>
                  <span className="home-cats__go" aria-hidden="true"><ArrowRight size={16} /></span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
