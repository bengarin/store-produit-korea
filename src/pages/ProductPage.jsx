import { useEffect, useState } from 'react';
import useMediaQuery from '../hooks/useMediaQuery.js';
import { useLocation, useNavigate, useParams, Link } from 'react-router-dom';
import ProductView from '../components/ProductView.jsx';
import ProductReviews from '../components/ProductReviews.jsx';
import useProductReviews from '../hooks/useProductReviews.js';
import RelatedProducts from '../components/RelatedProducts.jsx';
import Header from '../components/Header.jsx';
import SiteFooter from '../components/SiteFooter.jsx';
import { useCatalog } from '../context/CatalogContext.jsx';
import { STORE_CONFIG } from '../config/store.js';
import { useCart } from '../context/CartContext.jsx';
import { useToast } from '../context/ToastContext.jsx';
import { saveDirectOrder } from '../services/orderService.js';
import { quickOrderAllowed } from '../services/productService.js';
import QuickOrderForm from '../components/QuickOrderForm.jsx';
import { defaultVariant, unitPrice, variantLabel } from '../utils/variants.js';
import { productParams, track } from '../analytics/metaPixel.js';

// Fiche déjà comptée pour cette navigation (le double appel des effets en mode strict ne la recompte pas).
let lastViewKey = null;
import { useI18n } from '../i18n/I18nContext.jsx';

export default function ProductPage() {
  const { id } = useParams();
  const { getProductDetail, loadProductDetail, productDetailFailed, categoryLabel, config } = useCatalog();
  // Fiche complète (jointe à la page par le serveur, ou chargée ici) ; version carte en attendant.
  const product = getProductDetail(id);
  const needsDetail = product?.detail === false;
  useEffect(() => {
    if (needsDetail) loadProductDetail(id);
  }, [needsDetail, id, loadProductDetail]);
  // Avis de CE produit (approuvés) : résumé près du titre + section dédiée.
  const reviews = useProductReviews(product?.slug || id);
  const navigate = useNavigate();
  const { addItem, favorites, toggleFavorite, maxQty } = useCart();
  const showToast = useToast();
  const [qty, setQty] = useState(1);
  const desktop = useMediaQuery('(min-width: 860px)');
  const { t } = useI18n();
  const { key: locationKey } = useLocation();

  // ViewContent : une fois par consultation de fiche (prix réel de la variante affichée par défaut).
  useEffect(() => {
    if (!product) return;
    const viewKey = `${locationKey}|${product.id}`;
    if (viewKey === lastViewKey) return;
    lastViewKey = viewKey;
    track('ViewContent', productParams(product, unitPrice(product, defaultVariant(product))));
  }, [product, locationKey]);

  if (!product) {
    return (
      <>
        <Header />
        <main className="container empty-state">
          <h1>{t('pdp.notFoundTitle')}</h1>
          <p>{t('pdp.notFoundText')}</p>
          <Link className="btn btn--primary" to="/produits">{t('pdp.seeProducts')}</Link>
        </main>
      </>
    );
  }

  // Version carte seulement (navigation depuis une liste) : on attend la fiche complète (quelques Ko).
  if (needsDetail) {
    const failed = productDetailFailed(id);
    return (
      <>
        <Header />
        {failed ? (
          <main className="container empty-state" role="alert">
            <h1>{t('catalog.errorTitle')}</h1>
            <p>{t('catalog.errorText')}</p>
            <button type="button" className="btn btn--primary" onClick={() => loadProductDetail(id)}>{t('common.retry')}</button>
          </main>
        ) : (
          <main className="container"><div className="page-loading page-loading--inline" aria-label={t('common.loading')} /></main>
        )}
      </>
    );
  }

  const isFav = favorites.includes(product.id);
  const changeQty = (q) => setQty(Math.max(1, Math.min(maxQty, q)));

  // `variant` = variante choisie sur la fiche (null en mode démo).
  const handleAdd = (variant) => {
    addItem(product.id, qty, variant?.id);
    const label = variantLabel(product, variant);
    showToast(t('toast.addedQty', { qty, name: `${product.displayName}${label ? ` (${label})` : ''}` }));
  };
  // Commande rapide : formulaire court sur la fiche (même commande que la page de commande, panier intact).
  const quickOrder = quickOrderAllowed(product, config?.quickOrderEnabled);
  const handleBuyNow = (variant) => {
    // Achat direct : n'utilise PAS le panier.
    saveDirectOrder(variant ? { id: product.id, variantId: variant.id, qty } : { id: product.id, qty });
    navigate('/commande?mode=direct');
  };

  return (
    <>
      <Header />
      <ProductView
        key={product.id}
        product={product}
        categoryLabel={categoryLabel}
        deliveryFee={config?.deliveryFee}
        qty={qty}
        onQtyChange={changeQty}
        maxQty={maxQty}
        isFav={isFav}
        onToggleFavorite={toggleFavorite}
        onAdd={handleAdd}
        onBuyNow={handleBuyNow}
        showDemoNotices={STORE_CONFIG.showDemoNotices}
        desktop={desktop}
        reviews={reviews}
        quickOrder={quickOrder}
        renderQuickOrder={({ variant }) => (
          <QuickOrderForm product={product} variant={variant} initialQty={qty} maxQty={maxQty} />
        )}
      />
      <ProductReviews product={product} reviews={reviews} />
      <RelatedProducts product={product} />
      <SiteFooter />
    </>
  );
}
