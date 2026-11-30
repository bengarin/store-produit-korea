import { useState } from 'react';
import { Check, Copy, KeyRound, Plus } from 'lucide-react';
import { admin } from '../api.js';
import { useApi } from '../hooks.js';
import { useToast } from '../../context/ToastContext.jsx';
import { formatDate } from '../format.js';
import { Badge, Button, Card, ErrorState, Field, Notice, SkeletonRows } from './ui.jsx';

const STATE = {
  active: { label: 'Active', tone: 'success' },
  expired: { label: 'Expirée', tone: 'muted' },
  revoked: { label: 'Révoquée', tone: 'danger' },
};

/**
 * Réglages → Accès API (Claude Code) — Propriétaire uniquement.
 * La clé n'est affichée qu'UNE fois, juste après sa création : le serveur n'en garde qu'une empreinte.
 */
export default function ApiTokensCard() {
  const showToast = useToast();
  const { data, error, reload } = useApi('/auth/api-tokens');
  const [name, setName] = useState('Claude Code');
  const [days, setDays] = useState(90);
  const [created, setCreated] = useState(null); // { name, secret } — affichée une seule fois
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(null);
  const [formError, setFormError] = useState(null);

  if (error) return <Card title="Accès API (Claude Code)"><ErrorState error={error} onRetry={reload} /></Card>;
  if (!data) return <Card title="Accès API (Claude Code)"><SkeletonRows rows={2} /></Card>;

  const create = async (e) => {
    e.preventDefault();
    setFormError(null);
    setBusy('create');
    try {
      const res = await admin.post('/auth/api-tokens', { name: name.trim() || 'Claude Code', days: Number(days) });
      setCreated({ name: res.name, secret: res.secret });
      setCopied(false);
      reload();
    } catch (err) {
      setFormError(err.message);
    } finally {
      setBusy(null);
    }
  };
  const revoke = async (t) => {
    if (!window.confirm(`Révoquer la clé « ${t.name} » ? Claude Code ne pourra plus l'utiliser (irréversible).`)) return;
    setBusy(t.id);
    try {
      await admin.post(`/auth/api-tokens/${t.id}/revoke`);
      showToast('Clé révoquée');
      reload();
    } catch (err) {
      showToast(err.message, 'info');
    } finally {
      setBusy(null);
    }
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(created.secret);
      setCopied(true);
    } catch {
      showToast('Copie impossible : sélectionnez la clé et copiez-la à la main.', 'info');
    }
  };

  return (
    <Card title={<><KeyRound size={17} aria-hidden="true" /> Accès API (Claude Code)</>}>
      <p className="adm-footnote">
        Une clé permet à Claude Code de gérer le <strong>contenu</strong> du site (produits, catégories, collections,
        filtres, traductions, blog, page d’accueil, médias, avis) : consulter, créer, modifier, publier et supprimer.
        Elle n’ouvre jamais les commandes, les clients, les réglages ni les comptes. Toutes ses actions sont enregistrées
        au nom « Assistant Claude (API) ».
      </p>

      {created && (
        <Notice tone="warning" icon={KeyRound}>
          <p><strong>Clé « {created.name} » créée. Copiez-la maintenant : elle ne sera plus jamais affichée.</strong></p>
          <p className="adm-api-secret"><code>{created.secret}</code></p>
          <p>
            <Button size="sm" variant="secondary" icon={copied ? Check : Copy} onClick={copy}>{copied ? 'Copiée' : 'Copier'}</Button>{' '}
            <Button size="sm" variant="ghost" onClick={() => setCreated(null)}>J’ai copié la clé, masquer</Button>
          </p>
          <p className="adm-footnote">Ne la collez jamais dans une conversation, un e-mail ou un fichier envoyé sur GitHub.</p>
        </Notice>
      )}

      {data.items.length > 0 ? (
        <ul className="adm-api-tokens">
          {data.items.map((t) => (
            <li key={t.id}>
              <div>
                <strong>{t.name}</strong> <Badge tone={STATE[t.state].tone}>{STATE[t.state].label}</Badge>
                <div className="adm-muted">
                  <code>{t.prefix}</code> · créée le {formatDate(t.createdAt)}
                  {t.state === 'active' && ` · expire le ${formatDate(t.expiresAt)}`}
                  {' · '}dernière utilisation : {t.lastUsedAt ? formatDate(t.lastUsedAt) : 'jamais'}
                </div>
              </div>
              {t.state === 'active' && (
                <Button size="sm" variant="secondary" loading={busy === t.id} onClick={() => revoke(t)}>Révoquer</Button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="adm-muted">Aucune clé pour l’instant.</p>
      )}

      <form onSubmit={create} className="adm-form-grid" noValidate>
        <Field label="Nom de la clé" htmlFor="api-token-name" hint="Pour la reconnaître, ex. « Claude Code — ordinateur ».">
          <input id="api-token-name" className="adm-input" maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Validité" htmlFor="api-token-days">
          <select id="api-token-days" className="adm-input" value={days} onChange={(e) => setDays(e.target.value)}>
            <option value={30}>30 jours</option>
            <option value={90}>90 jours (recommandé)</option>
            <option value={180}>180 jours</option>
            <option value={365}>1 an</option>
          </select>
        </Field>
        {formError && <div className="adm-form-grid__full"><Notice tone="danger">{formError}</Notice></div>}
        <div className="adm-form-grid__full">
          <Button type="submit" icon={Plus} loading={busy === 'create'}>Créer une clé</Button>
        </div>
      </form>
    </Card>
  );
}
