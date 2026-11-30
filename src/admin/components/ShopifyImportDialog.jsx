import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { admin } from '../api.js';
import { Badge, Button, Modal } from './ui.jsx';

// Un lot = 2 produits avec leurs images : on laisse au serveur le temps de télécharger les images.
const BATCH_TIMEOUT_MS = 120000;
const OUTCOME = {
  created: { label: 'Ajouté', tone: 'success' },
  skipped: { label: 'Déjà présent', tone: 'muted' },
  failed: { label: 'Échec', tone: 'danger' },
};

/**
 * Import Shopify depuis la page Produits : AJOUT SEULEMENT. Les produits déjà présents ne sont ni modifiés,
 * ni remplacés, ni supprimés. Import par lots (reprise possible à l'endroit exact où il s'est arrêté).
 */
export default function ShopifyImportDialog({ open, onClose, onImported }) {
  const [config, setConfig] = useState(null); // { configured, shop, message }
  const [phase, setPhase] = useState('idle'); // idle | running | stopping | paused | done | error
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const cursor = useRef(null);
  const stop = useRef(false);

  useEffect(() => {
    if (!open) return;
    setConfig(null);
    admin.get('/products/shopify-import')
      .then(setConfig)
      .catch((err) => setConfig({ configured: false, message: err.message }));
  }, [open]);

  const run = async () => {
    stop.current = false;
    setError('');
    setPhase('running');
    try {
      for (;;) {
        const res = await admin.post('/products/shopify-import', { after: cursor.current }, { timeout: BATCH_TIMEOUT_MS });
        setItems((list) => [...list, ...res.items]);
        if (res.items.some((i) => i.outcome === 'created')) onImported?.();
        cursor.current = res.next;
        if (res.done) {
          setPhase('done');
          return;
        }
        if (stop.current) {
          setPhase('paused');
          return;
        }
      }
    } catch (err) {
      setError(err.fieldMessage?.('shopify') || err.message);
      setPhase('error');
    }
  };

  const restart = () => {
    cursor.current = null;
    setItems([]);
    run();
  };

  const busy = phase === 'running' || phase === 'stopping';
  const count = (o) => items.filter((i) => i.outcome === o).length;
  const images = items.reduce((n, i) => n + (i.images || 0), 0);
  const close = () => {
    if (busy) return; // fermer pendant un lot laisserait l'import à moitié affiché
    onClose();
  };

  const footer = (
    <>
      {busy && (
        <Button variant="secondary" onClick={() => { stop.current = true; setPhase('stopping'); }} disabled={phase === 'stopping'}>
          {phase === 'stopping' ? 'Arrêt après ce lot…' : 'Arrêter'}
        </Button>
      )}
      {!busy && <Button variant="secondary" onClick={close}>Fermer</Button>}
      {phase === 'idle' && <Button onClick={run} disabled={!config?.configured}>Lancer l'import</Button>}
      {(phase === 'paused' || phase === 'error') && <Button onClick={run}>Reprendre</Button>}
      {phase === 'done' && <Button variant="secondary" onClick={restart}>Relancer (nouveaux produits seulement)</Button>}
    </>
  );

  return (
    <Modal open={open} onClose={close} title="Importer les produits depuis Shopify" footer={footer} size="lg">
      <div className="adm-shopify-import">
        <ul className="adm-shopify-import__rules">
          <li>Récupère <strong>tous les produits Shopify</strong> (actifs, brouillons et archivés) avec leurs variantes et <strong>toutes leurs images</strong>, enregistrées dans le projet et rattachées à chaque produit.</li>
          <li><strong>Ajout seulement</strong> : un produit déjà présent (même identifiant Shopify, même identifiant URL ou même nom) est ignoré. Rien n'est modifié, remplacé ni supprimé.</li>
          <li>Un produit actif dans Shopify est mis en ligne s'il est complet ; sinon, et pour les brouillons ou archivés Shopify, il est créé en brouillon.</li>
          <li>Shopify n'est jamais modifié (lecture seule).</li>
        </ul>

        {config === null && <p className="adm-muted">Vérification de la connexion à Shopify…</p>}
        {config && !config.configured && (
          <p className="adm-shopify-import__error" role="alert">
            Shopify n'est pas configuré sur le serveur : {config.message} Ajoutez SHOPIFY_STORE_DOMAIN et SHOPIFY_ADMIN_TOKEN
            (jeton d'une application personnalisée Shopify avec le seul droit <code>read_products</code>) aux variables
            d'environnement du serveur, puis redémarrez-le.
          </p>
        )}
        {config?.configured && phase === 'idle' && <p className="adm-muted">Boutique : {config.shop}</p>}

        {items.length > 0 && (
          <p className="adm-shopify-import__summary" aria-live="polite">
            {items.length} produit{items.length > 1 ? 's' : ''} traité{items.length > 1 ? 's' : ''} · <strong>{count('created')} ajouté{count('created') > 1 ? 's' : ''}</strong> ({images} image{images > 1 ? 's' : ''})
            · {count('skipped')} déjà présent{count('skipped') > 1 ? 's' : ''} · {count('failed')} échec{count('failed') > 1 ? 's' : ''}
            {busy && ' · import en cours…'}
            {phase === 'done' && ' · terminé.'}
            {phase === 'paused' && ' · en pause.'}
          </p>
        )}
        {error && (
          <p className="adm-shopify-import__error" role="alert">
            {error} Cliquez sur « Reprendre » : l'import repart du lot interrompu, sans doublon.
          </p>
        )}

        {items.length > 0 && (
          <ol className="adm-shopify-import__list">
            {[...items].reverse().map((i) => (
              <li key={i.shopifyId}>
                <Badge tone={OUTCOME[i.outcome].tone}>{OUTCOME[i.outcome].label}</Badge>
                <span className="adm-shopify-import__title">
                  {i.productId ? <Link to={`/admin/products/${i.productId}`}>{i.title}</Link> : i.title}
                </span>
                <span className="adm-muted">
                  {i.outcome === 'created'
                    ? `${i.status === 'active' ? 'en ligne' : 'brouillon'} · ${i.images}/${i.imagesExpected} image${i.imagesExpected > 1 ? 's' : ''}`
                    : i.message}
                  {i.blocked?.length > 0 && ` · à compléter : ${i.blocked.join(' ; ')}`}
                  {i.notes?.length > 0 && ` · ${i.notes.join(' ; ')}`}
                </span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </Modal>
  );
}
