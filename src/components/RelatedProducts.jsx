import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import ProductCard from './ProductCard.jsx';
import { useCatalog } from '../context/CatalogContext.jsx';
import { useCart } from '../context/CartContext.jsx';
import useQuickAdd from '../hooks/useQuickAdd.js';
import useDragScroll from '../hooks/useDragScroll.js';
import { useI18n } from '../i18n/I18nContext.jsx';
import { relatedProducts } from '../utils/related.js';

const reduceMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

/**
 * « Vous aimerez aussi » : jusqu'à 8 autres produits réels du catalogue, en cartes épurées (photo carrée, puis nom et
 * prix dans un bloc clair ; toute la carte mène à la fiche), dans un carrousel qui défile horizontalement :
 * 4 cartes visibles sur ordinateur, 3 sur tablette, 2 et un bout de la suivante sur mobile (glisser au doigt).
 * Flèches ‹ › discrètes posées sur les photos (ordinateur et tablette), masquées au début / à la fin ;
 * la rangée se glisse aussi à la souris (ordinateur) ou au doigt (mobile). Barre de défilement cachée.
 */
export default function RelatedProducts({ product }) {
  const { products } = useCatalog();
  const { favorites, toggleFavorite } = useCart();
  const handleAdd = useQuickAdd();
  const { t } = useI18n();
  const list = useMemo(() => relatedProducts(products, product), [products, product]);
  const track = useRef(null);
  const frame = useRef(0);
  const [edges, setEdges] = useState({ atStart: true, atEnd: true, cardW: 0 });
  useDragScroll(track, [list.length]);

  const measure = useCallback(() => {
    const el = track.current;
    if (!el) return;
    const scrolled = Math.abs(el.scrollLeft); // en arabe, scrollLeft est négatif
    const cardW = el.firstElementChild ? Math.round(el.firstElementChild.getBoundingClientRect().width) : 0;
    setEdges({ atStart: scrolled < 4, atEnd: scrolled + el.clientWidth >= el.scrollWidth - 4, cardW });
  }, []);

  useEffect(() => {
    measure();
    window.addEventListener('resize', measure);
    return () => {
      window.removeEventListener('resize', measure);
      cancelAnimationFrame(frame.current);
    };
  }, [measure, list.length]);

  const onScroll = () => {
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(measure);
  };

  // Une flèche fait avancer d'une carte (en arabe, « suivant » va vers la gauche).
  const step = (dir) => {
    const el = track.current;
    const first = el?.firstElementChild;
    if (!first) return;
    const gap = parseFloat(getComputedStyle(el).columnGap) || 0;
    const rtl = getComputedStyle(el).direction === 'rtl';
    const distance = (first.getBoundingClientRect().width + gap) * dir * (rtl ? -1 : 1);
    el.scrollBy({ left: distance, behavior: reduceMotion() ? 'auto' : 'smooth' });
  };

  if (!list.length) return null;

  return (
    <section className="related" aria-labelledby="related-title">
      <div className="container">
        <header className="section-head related__head">
          <h2 className="section-title related__title" id="related-title">{t('related.title')}</h2>
        </header>
        <div className="related__carousel" role="region" aria-roledescription={t('carousel.role')} aria-labelledby="related-title"
          style={edges.cardW ? { '--card-w': `${edges.cardW}px` } : undefined}>
          {!edges.atStart && (
            <button type="button" className="related__arrow related__arrow--prev" onClick={() => step(-1)} aria-label={t('carousel.prev')}>
              <ChevronLeft size={20} strokeWidth={1.8} />
            </button>
          )}
          <div className="related__track" ref={track} onScroll={onScroll} tabIndex={0}>
            {list.map((p, i) => (
              <div className="related__slide" key={p.id} role="group" aria-roledescription={t('carousel.slide')} aria-label={t('carousel.position', { index: i + 1, total: list.length })}>
                <ProductCard product={p} index={i} linked compact animate={false}
                  isFavorite={favorites.includes(p.id)} onToggleFavorite={toggleFavorite} onAdd={handleAdd} />
              </div>
            ))}
          </div>
          {!edges.atEnd && (
            <button type="button" className="related__arrow related__arrow--next" onClick={() => step(1)} aria-label={t('carousel.next')}>
              <ChevronRight size={20} strokeWidth={1.8} />
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
