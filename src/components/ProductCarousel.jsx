import { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import ProductCard from './ProductCard.jsx';
import { useCart } from '../context/CartContext.jsx';
import useQuickAdd from '../hooks/useQuickAdd.js';
import useDragScroll from '../hooks/useDragScroll.js';
import { useI18n } from '../i18n/I18nContext.jsx';

// Au-delà, les points ne tiennent plus sur une ligne d'un petit écran (26 px chacun, 320 px de large).
const MAX_DOTS = 8;

const reduceMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

/**
 * Carrousel natif (scroll-snap) : glisser au doigt sur mobile, flèches sur desktop.
 * 1 carte visible (mobile) → 2 (tablette) → 3 (desktop), défini en CSS.
 */
export default function ProductCarousel({ products, label, catalog = false }) {
  const track = useRef(null);
  const frame = useRef(0);
  const [state, setState] = useState({ index: 0, pages: 1, atStart: true, atEnd: false });
  const { favorites, toggleFavorite } = useCart();
  const handleAdd = useQuickAdd();
  const { t } = useI18n();
  // Ordinateur : la rangée se glisse aussi à la souris (le doigt garde le défilement natif).
  useDragScroll(track, [products.length]);

  const measure = useCallback(() => {
    const el = track.current;
    if (!el || !el.firstElementChild) return;
    const gap = parseFloat(getComputedStyle(el).columnGap) || 0;
    const step = el.firstElementChild.getBoundingClientRect().width + gap;
    const perView = Math.max(1, Math.round((el.clientWidth + gap) / step));
    // En arabe (RTL), scrollLeft part de 0 et devient négatif : on raisonne sur la distance parcourue.
    const scrolled = Math.abs(el.scrollLeft);
    setState({
      index: Math.round(scrolled / step),
      pages: Math.max(1, products.length - perView + 1),
      atStart: scrolled < 4,
      atEnd: scrolled + el.clientWidth >= el.scrollWidth - 4,
    });
  }, [products.length]);

  useEffect(() => {
    measure();
    window.addEventListener('resize', measure);
    return () => {
      window.removeEventListener('resize', measure);
      cancelAnimationFrame(frame.current);
    };
  }, [measure]);

  const onScroll = () => {
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(measure);
  };

  const goTo = (i) => {
    const el = track.current;
    const card = el?.children[i];
    if (!card) return;
    const first = el.firstElementChild;
    const rtl = getComputedStyle(el).direction === 'rtl';
    const distance = rtl
      ? first.offsetLeft + first.offsetWidth - (card.offsetLeft + card.offsetWidth)
      : card.offsetLeft - first.offsetLeft;
    el.scrollTo({ left: rtl ? -distance : distance, behavior: reduceMotion() ? 'auto' : 'smooth' });
  };

  return (
    <div className="carousel" role="region" aria-roledescription={t('carousel.role')} aria-label={label || t('carousel.label')}>
      <button className="carousel__arrow carousel__arrow--prev" onClick={() => goTo(Math.max(0, state.index - 1))} disabled={state.atStart} aria-label={t('carousel.prev')}>
        <ChevronLeft size={20} />
      </button>
      <div className="carousel__track" ref={track} onScroll={onScroll} tabIndex={0}>
        {products.map((p, i) => (
          <div className="carousel__slide" key={p.id} role="group" aria-roledescription={t('carousel.slide')} aria-label={t('carousel.position', { index: i + 1, total: products.length })}>
            {catalog
              ? <ProductCard product={p} animate={false} catalogLayout hoverSwap isFavorite={favorites.includes(p.id)} onToggleFavorite={toggleFavorite} onAdd={handleAdd} />
              : <ProductCard product={p} variant="scene" animate={false} isFavorite={favorites.includes(p.id)} onToggleFavorite={toggleFavorite} onAdd={handleAdd} />}
          </div>
        ))}
      </div>
      <button className="carousel__arrow carousel__arrow--next" onClick={() => goTo(Math.min(products.length - 1, state.index + 1))} disabled={state.atEnd} aria-label={t('carousel.next')}>
        <ChevronRight size={20} />
      </button>
      {state.pages > MAX_DOTS && (
        // Beaucoup de produits : compteur « 3 / 12 » (une longue rangée de points élargissait la page sur mobile).
        <p className="carousel__count" aria-hidden="true">{Math.min(state.index, state.pages - 1) + 1} / {state.pages}</p>
      )}
      {state.pages > 1 && state.pages <= MAX_DOTS && (
        <div className="carousel__dots">
          {Array.from({ length: state.pages }, (_, i) => (
            <button key={i} className={`carousel__dot ${i === Math.min(state.index, state.pages - 1) ? 'is-active' : ''}`} onClick={() => goTo(i)} aria-label={t('carousel.goTo', { index: i + 1 })} aria-current={i === state.index ? 'true' : undefined} />
          ))}
        </div>
      )}
    </div>
  );
}
