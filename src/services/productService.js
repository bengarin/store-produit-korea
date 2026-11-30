/**
 * Produits — seul point d'accès au catalogue.
 * Local : src/data/local/products.js (+ photos) · API : GET /products
 */
import { DATA_SOURCE } from '../config/env.js';
import { api } from '../api/client.js';
import { ENDPOINTS } from '../api/endpoints.js';
import { LOCAL_PRODUCTS } from '../data/local/products.js';
import { PRODUCT_IMAGES } from '../data/local/productImages.js';

/**
 * Forme unique utilisée par l'interface, quelle que soit la source.
 * Les clés d'images (cardImage, mainImage, galleryImages, image, sceneImage, hoverImage)
 * viennent du dossier local ou, plus tard, des URL renvoyées par l'API.
 */
const toNumberOrNull = (value) => (value == null || value === '' || Number.isNaN(Number(value)) ? null : Number(value));

function normalizeVariant(v) {
  return {
    id: v.id,
    title: v.title || '',
    sku: v.sku || '',
    price: Number(v.price),
    compareAtPrice: toNumberOrNull(v.compareAtPrice),
    available: v.available === true,
    // Ancien format sans `availability` : non disponible = « Indisponible » (jamais supposé en stock).
    availability: v.availability || (v.available === true ? 'available' : 'unavailable'),
    isDefault: Boolean(v.isDefault),
    options: v.options || {},
    image: v.image || null,
  };
}

export function normalizeProduct(raw, images = {}) {
  const gallery = images.galleryImages || raw.images || [];
  const main = images.mainImage || gallery[0] || images.cardImage || null;
  return {
    id: raw.id,
    slug: raw.slug || raw.id,
    brand: raw.brand,
    name: raw.name,
    displayName: raw.displayName || `${raw.brand} ${raw.name}`,
    cardLine: raw.cardLine || '',
    price: Number(raw.price),
    categories: raw.categories || [],
    summary: raw.summary || '',
    descriptionHtml: raw.descriptionHtml || '',
    highlights: raw.highlights || [],
    ingredients: raw.ingredients || [],
    usage: raw.usage || [],
    benefits: raw.benefits || [],
    skinTypes: raw.skinTypes || '',
    // Valeurs de filtre (« groupe:valeur », Admin → Filtres) et première mise en ligne (tri « Nouveautés »).
    filters: Array.isArray(raw.filters) ? raw.filters : [],
    // Collections (Admin → Collections) et pays de fabrication (code ISO, absent = non renseigné).
    collections: Array.isArray(raw.collections) ? raw.collections : [],
    origin: raw.origin || '',
    publishedAt: raw.publishedAt || null,
    stock: raw.stock ?? null, // inconnu en local
    // Variantes et prix barré (mode API). Mode démo : aucune variante, produit disponible, pas de prix barré.
    compareAtPrice: toNumberOrNull(raw.compareAtPrice),
    inStock: raw.inStock !== false,
    options: (raw.options || []).filter((o) => o && o.name && Array.isArray(o.values)),
    variants: (raw.variants || []).map(normalizeVariant),
    cardImage: images.cardImage || main,
    mainImage: main,
    galleryImages: gallery,
    image: images.image || main,
    sceneImage: images.sceneImage || main,
    hoverImage: images.hoverImage || null,
    // 2e photo de la galerie (survol des cartes du catalogue) ; version « carte » : fournie à part par l'API.
    secondImage: images.secondImage || gallery[1] || null,
    // Contenus traduits saisis dans l'administration (mode API) : { ar: { displayName, summary, … } }.
    translations: raw.translations || {},
    // Visuels marketing (colonne de droite de la fiche), distincts des photos du produit.
    marketing: Array.isArray(raw.marketing) ? raw.marketing : [],
    // Commande rapide : « on », « off » ou « inherit » (= réglage de la boutique, config.quickOrderEnabled).
    quickOrder: ['on', 'off'].includes(raw.quickOrder) ? raw.quickOrder : 'inherit',
    // Note des avis APPROUVÉS (mode API, présente seulement s'il en existe) ; null = aucune étoile affichée.
    // Version « carte » (listes, données de démarrage) : textes longs et galerie absents → fiche à charger.
    detail: raw.detail !== false,
    reviews: raw.reviews?.count > 0 && Number.isFinite(Number(raw.reviews.average))
      ? { count: Number(raw.reviews.count), average: Number(raw.reviews.average) } : null,
  };
}

const TRANSLATABLE = ['displayName', 'cardLine', 'summary', 'descriptionHtml', 'ingredients', 'usage', 'benefits', 'skinTypes'];
const filled = (v) => (Array.isArray(v) ? v.length > 0 : Boolean(v));

/**
 * Produit dans la langue demandée : chaque champ traduit remplace le français, un champ non traduit reste en français.
 * `nameFr` garde le nom d'origine (mesure d'audience, commandes).
 */
export function localizeProduct(product, lang) {
  const tr = product.translations?.[lang];
  if (lang === 'fr' || !tr) return product;
  const out = { ...product, nameFr: product.displayName };
  TRANSLATABLE.forEach((key) => { if (filled(tr[key])) out[key] = tr[key]; });
  if (Array.isArray(tr.highlights)) {
    out.highlights = product.highlights.map((h, i) => (tr.highlights[i] ? { ...h, label: tr.highlights[i] } : h));
  }
  return out;
}

/** Catégorie dans la langue demandée (libellé traduit s'il existe). */
export const localizeCategory = (category, lang) => {
  const label = category.translations?.[lang]?.label;
  return lang !== 'fr' && label ? { ...category, label } : category;
};

/** Collection dans la langue demandée (nom et description traduits s'ils existent). */
export const localizeCollection = (collection, lang) => {
  const tr = collection.translations?.[lang];
  if (lang === 'fr' || !tr) return collection;
  return { ...collection, label: tr.label || collection.label, description: tr.description || collection.description };
};

/** Commande rapide proposée pour ce produit : son propre choix, sinon le réglage de la boutique. */
export const quickOrderAllowed = (product, shopEnabled) => (
  product.quickOrder === 'inherit' ? Boolean(shopEnabled) : product.quickOrder === 'on'
);

/** Catalogue local normalisé, disponible immédiatement (sans réseau). */
export const LOCAL_CATALOG = LOCAL_PRODUCTS.map((p) => normalizeProduct(p, PRODUCT_IMAGES[p.id]));

/** Réponse de GET /products (ou données de démarrage) → produits au format de la boutique. */
export const normalizeProducts = (items) => (items || []).map((p) => normalizeProduct(p, p));

/** Catalogue pour les listes : version « carte » (sans les textes longs, chargés avec la fiche). */
export async function fetchProducts({ signal } = {}) {
  if (DATA_SOURCE === 'local') return LOCAL_CATALOG;
  const data = await api.get(`${ENDPOINTS.products}?fields=card`, { signal });
  return normalizeProducts(data?.items || data);
}

/** Fiche complète d'un produit (descriptions, ingrédients, galerie, visuels marketing). */
export async function fetchProductDetail(slug, { signal } = {}) {
  const data = await api.get(ENDPOINTS.product(slug), { signal });
  return normalizeProduct(data, data);
}

/** Mots des textes longs de chaque produit (FR + AR) : index de recherche, chargé quand on cherche. */
export async function fetchSearchIndex({ signal } = {}) {
  const data = await api.get(`${ENDPOINTS.products}?fields=search`, { signal });
  return data?.items || [];
}

/**
 * Visuels marketing à afficher dans la langue demandée :
 * - arabe : visuels arabes + sans texte ; si le produit n'a AUCUN visuel arabe, visuels français + sans texte ;
 * - français : visuels français + sans texte.
 */
export function marketingFor(product, lang) {
  const list = product.marketing || [];
  const wanted = lang === 'ar' && list.some((m) => m.language === 'ar') ? 'ar' : 'fr';
  return list.filter((m) => m.language === wanted || m.language === 'any');
}
