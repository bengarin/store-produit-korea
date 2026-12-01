import { memo, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Heart, ShoppingCart, Check, Leaf } from 'lucide-react';
import ProductImage from './ProductImage.jsx';
import Stars from './Stars.jsx';
import useReveal from '../hooks/useReveal.js';
import { formatPrice } from '../utils/currency.js';
import { useCatalog } from '../context/CatalogContext.jsx';
import { compareAtPrice, hasChoice, productStatus } from '../utils/variants.js';
import { useI18n } from '../i18n/I18nContext.jsx';

// `linked` : toute la carte mène à la fiche (le nom du produit couvre la carte ; favoris et panier restent au-dessus).
// `hoverSwap` : au survol (souris uniquement), 2e photo du même produit en fondu ; sur écran tactile, photo principale.
// `catalogLayout` : présentation de la page catalogue (maquette) — cœur à côté du prix, un seul bouton, note réelle seulement.
// `compact` : carte épurée (« Vous aimerez aussi ») — photo, puis nom et prix dans un bloc clair ; toute la carte mène
//   à la fiche (ni favori ni bouton panier sur la carte).
function ProductCard({ product, index = 0, isFavorite, onToggleFavorite, onAdd, animate = true, variant = 'default', linked = false, hoverSwap = false, catalogLayout = false, compact = false }) {
  const { categoryLabel, topCategory } = useCatalog();
  const { t, tc, autoDir } = useI18n();
  const scene = variant === 'scene';
  const url = `/produits/${product.id}`;
  const [revealRef, visible] = useReveal();
  const [added, setAdded] = useState(false);
  const timer = useRef();
  useEffect(() => () => clearTimeout(timer.current), []);

  const status = productStatus(product);
  const canBuy = status === 'available';
  const choice = hasChoice(product);
  const compare = compareAtPrice(product, null);
  const statusLabel = canBuy ? '' : t(`status.${status}`);
  const name = product.displayName;
  const mainImage = scene ? product.image : product.cardImage;
  const second = hoverSwap && !scene ? (product.hoverImage || product.secondImage) : null;
  const swap = second && second.src !== mainImage?.src ? second : null;

  const favButton = (
    <button
      className={`fav-btn ${catalogLayout ? 'fav-btn--inline' : ''} ${isFavorite ? 'is-active' : ''}`}
      onClick={() => onToggleFavorite(product.id)}
      aria-pressed={isFavorite}
      aria-label={isFavorite ? t('card.favRemove', { name }) : t('card.favAdd', { name })}
    >
      <Heart size={catalogLayout ? 21 : 19} strokeWidth={1.6} />
    </button>
  );

  const handleAdd = () => {
    if (onAdd(product) === false) return; // fiche ouverte pour choisir une option, ou produit indisponible
    setAdded(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setAdded(false), 1400);
  };

  return (
    <article
      ref={revealRef}
      className={`product-card ${scene ? 'product-card--scene' : ''}${catalogLayout ? ' product-card--catalog' : ''}${compact ? ' product-card--compact' : ''}${linked ? ' product-card--linked' : ''} ${animate ? `reveal ${visible ? 'is-visible' : ''}` : 'is-visible'}`}
      style={animate ? { '--reveal-delay': `${Math.min(index, 5) * 80}ms` } : undefined}
    >
      {!catalogLayout && !compact && favButton}
      {!catalogLayout && !compact && <span className="product-card__badge"><Leaf size={13} aria-hidden="true" />{[...new Set(product.categories.map(topCategory))].map((c) => tc(categoryLabel(c))).join(' · ')}</span>}
      <Link to={url} className="product-card__media" tabIndex={-1} aria-hidden="true">
        <ProductImage image={mainImage} />
        {scene && product.hoverImage && (
          <ProductImage image={product.hoverImage} className="product-card__hover" />
        )}
        {swap && <ProductImage image={swap} className="product-card__hover" />}
      </Link>
      {compact ? (
        <div className="product-card__body">
          <h3 className="product-card__name"><Link to={url}>{product.displayName}</Link></h3>
          <p className="product-card__price">
            {formatPrice(product.price)}
            {compare && <s className="product-card__compare"><span className="sr-only">{t('common.compareAt')}</span>{formatPrice(compare)}</s>}
            {!canBuy && <span className="product-card__stock">{statusLabel}</span>}
          </p>
        </div>
      ) : (
      <div className="product-card__body">
        <h3 className="product-card__name">
          <Link to={url}>{product.displayName}</Link>
        </h3>
        <p className="product-card__line" dir={autoDir}>{product.cardLine}</p>
        {catalogLayout && product.reviews && (
          <p className="product-card__rating">
            <Stars value={product.reviews.average} size={14} label={t('reviews.averageAria', { average: product.reviews.average })} />
            <span>({product.reviews.count})</span>
          </p>
        )}
        <div className="product-card__price-row">
        <p className="product-card__price">
          {formatPrice(product.price)}
          {compare && <s className="product-card__compare"><span className="sr-only">{t('common.compareAt')}</span>{formatPrice(compare)}</s>}
          {!canBuy && <span className="product-card__stock">{statusLabel}</span>}
        </p>
        {catalogLayout && favButton}
        </div>
        <div className="product-card__actions">
          {!scene && !catalogLayout && <Link to={url} className="btn btn--soft">{t('card.details')}</Link>}
          <button
            className={`btn btn--primary ${added ? 'is-added' : ''}`}
            onClick={handleAdd}
            disabled={!canBuy}
            aria-label={!canBuy ? t('card.statusNamed', { name, status: statusLabel })
              : choice ? t('card.chooseOptionOf', { name }) : t('card.addNamed', { name })}
          >
            {added ? <Check size={17} aria-hidden="true" /> : <ShoppingCart size={17} aria-hidden="true" />}
            <span>{added ? t('card.added') : !canBuy ? statusLabel : choice ? t('card.chooseOption') : t('common.addToCart')}</span>
          </button>
        </div>
      </div>
      )}
    </article>
  );
}

export default memo(ProductCard);
