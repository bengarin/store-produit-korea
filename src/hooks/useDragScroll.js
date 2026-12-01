import { useEffect } from 'react';

const THRESHOLD = 6; // px parcourus avant de considérer que c'est un glisser (en dessous : simple clic)
const reduceMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

/**
 * Glisser une rangée défilante avec la SOURIS (ordinateur). Le doigt (mobile, tablette) utilise déjà le défilement
 * natif du navigateur : on n'y touche pas.
 * - Pendant le glisser : défilement aimanté coupé (classe `is-dragging`), texte non sélectionnable.
 * - Au relâché : la rangée se cale en douceur sur la carte la plus proche (une de plus si le geste était rapide).
 * - Un glisser n'ouvre jamais la fiche : le clic qui suit est annulé. Un simple clic, lui, fonctionne normalement.
 * Fonctionne aussi en arabe (défilement de droite à gauche).
 */
export default function useDragScroll(ref, deps = []) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    let drag = null;
    let suppressClick = false;
    let settle = 0;

    const step = () => {
      const first = el.firstElementChild;
      const gap = parseFloat(getComputedStyle(el).columnGap) || 0;
      return first ? first.getBoundingClientRect().width + gap : el.clientWidth;
    };

    const onDown = (e) => {
      if (e.pointerType !== 'mouse' || e.button !== 0) return;
      clearTimeout(settle);
      suppressClick = false;
      drag = { id: e.pointerId, x: e.clientX, start: el.scrollLeft, moved: false, lastX: e.clientX, lastT: e.timeStamp, v: 0 };
    };
    const onMove = (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      const dx = e.clientX - drag.x;
      if (!drag.moved) {
        if (Math.abs(dx) < THRESHOLD) return;
        drag.moved = true;
        el.classList.add('is-dragging');
        el.setPointerCapture?.(e.pointerId);
      }
      const dt = Math.max(1, e.timeStamp - drag.lastT);
      drag.v = (e.clientX - drag.lastX) / dt; // px / ms, signe = sens du geste
      drag.lastX = e.clientX;
      drag.lastT = e.timeStamp;
      el.scrollLeft = drag.start - dx;
    };
    const onUp = (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      const { moved, v } = drag;
      drag = null;
      if (!moved) return;
      suppressClick = true;
      setTimeout(() => { suppressClick = false; }, 0); // si aucun clic ne suit (relâché hors de la rangée)
      el.releasePointerCapture?.(e.pointerId);
      // Carte la plus proche ; un geste rapide (> 0,4 px/ms) emmène à la carte suivante dans ce sens.
      const rtl = getComputedStyle(el).direction === 'rtl';
      const s = step();
      const max = el.scrollWidth - el.clientWidth;
      const pos = Math.abs(el.scrollLeft);
      let index = Math.round(pos / s);
      if (Math.abs(v) > 0.4) {
        const forward = rtl ? v > 0 : v < 0; // vers les produits suivants
        index = forward ? Math.ceil(pos / s) : Math.floor(pos / s);
      }
      const target = Math.min(max, Math.max(0, index * s));
      el.scrollTo({ left: rtl ? -target : target, behavior: reduceMotion() ? 'auto' : 'smooth' });
      // L'aimantation revient une fois la rangée calée (sinon elle interromprait l'animation).
      settle = setTimeout(() => el.classList.remove('is-dragging'), reduceMotion() ? 0 : 450);
    };
    const onClick = (e) => {
      if (!suppressClick) return;
      suppressClick = false;
      e.preventDefault();
      e.stopPropagation();
    };
    const onDragStart = (e) => e.preventDefault(); // pas de « fantôme » d'image ou de lien pendant le glisser

    el.addEventListener('pointerdown', onDown);
    el.addEventListener('pointermove', onMove);
    el.addEventListener('pointerup', onUp);
    el.addEventListener('pointercancel', onUp);
    el.addEventListener('click', onClick, true);
    el.addEventListener('dragstart', onDragStart);
    return () => {
      clearTimeout(settle);
      el.removeEventListener('pointerdown', onDown);
      el.removeEventListener('pointermove', onMove);
      el.removeEventListener('pointerup', onUp);
      el.removeEventListener('pointercancel', onUp);
      el.removeEventListener('click', onClick, true);
      el.removeEventListener('dragstart', onDragStart);
      el.classList.remove('is-dragging');
    };
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
}
