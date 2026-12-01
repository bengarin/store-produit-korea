import { useMemo } from 'react';
import ProductCard from './ProductCard.jsx';
import { useCatalog } from '../context/CatalogContext.jsx';
import { useCart } from '../context/CartContext.jsx';
import useQuickAdd from '../hooks/useQuickAdd.js';
import { useI18n } from '../i18n/I18nContext.jsx';
import { relatedProducts } from '../utils/related.js';

// Grille régulière de 4 cartes (4 colonnes sur ordinateur et tablette, 2 × 2 sur mobile).
const RELATED_COUNT = 4;

/**
 * « Vous aimerez aussi » : 4 autres produits réels du catalogue, dans le style des cartes de la page catalogue
 * (photo carrée, puis nom et prix dans un bloc clair). Toute la carte mène à la fiche.
 */
export default function RelatedProducts({ product }) {
  const { products } = useCatalog();
  const { favorites, toggleFavorite } = useCart();
  const handleAdd = useQuickAdd();
  const { t } = useI18n();
  const list = useMemo(() => relatedProducts(products, product, { max: RELATED_COUNT }), [products, product]);
  if (!list.length) return null;

  return (
    <section className="related" aria-labelledby="related-title">
      <div className="container">
        <header className="section-head related__head">
          <h2 className="section-title related__title" id="related-title">{t('related.title')}</h2>
        </header>
        {/* Nombre de colonnes adapté au nombre de produits : cartes centrées, sans grand vide. */}
        <div className="product-grid product-grid--related" style={{ '--related-count': list.length }}>
          {list.map((p, i) => (
            <ProductCard key={p.id} product={p} index={i} linked compact
              isFavorite={favorites.includes(p.id)} onToggleFavorite={toggleFavorite} onAdd={handleAdd} />
          ))}
        </div>
      </div>
    </section>
  );
}
