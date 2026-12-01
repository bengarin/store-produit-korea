import { useEffect, useRef } from 'react';

const GAP = 20; // espace entre la barre de navigation (ou le bas de l'écran) et la colonne

/**
 * Colonne de filtres « collante dans les deux sens » (ordinateur uniquement), SANS défilement interne :
 * c'est la page qui défile.
 * - Colonne plus courte que l'écran : elle se fixe sous la barre de navigation.
 * - Colonne plus haute que l'écran : elle défile d'abord avec la page ; en descendant, elle se fixe quand son
 *   bas atteint le bas de l'écran ; en remontant, elle se fixe quand son haut atteint la barre de navigation.
 *   Tous les filtres restent ainsi accessibles, du haut au bas de la page.
 * Technique : `position: sticky` dont la valeur `top` suit le défilement, bornée entre les deux positions.
 */
// `active` : la colonne est affichée (relance le calcul quand elle apparaît sans rechargement de la page).
export default function useStickySidebar({ minWidth = 1000, active = true } = {}) {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!active || !el || typeof window === 'undefined') return undefined;
    const media = window.matchMedia(`(min-width: ${minWidth}px)`);
    let top = null;
    let lastY = window.scrollY;
    let frame = 0;

    const bounds = () => {
      const header = document.querySelector('.site-header');
      const max = (header ? header.getBoundingClientRect().height : 0) + GAP; // fixée sous la navigation
      const min = Math.min(max, window.innerHeight - el.offsetHeight - GAP); // bas de la colonne en bas d'écran
      return { min, max };
    };
    const apply = (value) => {
      top = value;
      el.style.top = `${Math.round(value)}px`;
    };
    const reset = () => {
      top = null;
      el.style.top = '';
    };
    const update = () => {
      frame = 0;
      if (!media.matches) {
        reset();
        return;
      }
      const { min, max } = bounds();
      const y = window.scrollY;
      const delta = y - lastY;
      lastY = y;
      const current = top ?? Math.min(max, Math.max(min, el.getBoundingClientRect().top));
      apply(Math.min(max, Math.max(min, current - delta)));
    };
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };

    update();
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    media.addEventListener?.('change', schedule);
    // Sections repliées / dépliées, catégories qui changent : la hauteur de la colonne change.
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(schedule) : null;
    observer?.observe(el);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('scroll', schedule);
      window.removeEventListener('resize', schedule);
      media.removeEventListener?.('change', schedule);
      observer?.disconnect();
      reset();
    };
  }, [minWidth, active]);

  return ref;
}
