# API « Contenu » pour Claude Code — étape 1 : clé d'accès

## Ce que la clé permet

Le compte de service **« Assistant Claude (API) »** (rôle *Gestionnaire de contenu (API)*) peut, via
`https://VOTRE-SITE/api/v1/admin/…` : consulter, créer, modifier, publier et supprimer

- produits, variantes, images, visuels marketing, médiathèque ;
- catégories, sous-catégories, collections, filtres ;
- traductions arabes de ces contenus ;
- articles de blog FR/AR ;
- page d'accueil (thème : brouillon, publication, versions ; bannières) ;
- avis clients (boutique et produits) : consultation et modération.

Les règles du site restent valables (ex. un produit actif ou déjà commandé ne peut pas être supprimé : l'archiver).

**Jamais** : commandes, factures, clients, stock et mouvements, codes promo, livraison, statistiques, newsletter,
e-mails, réglages, comptes de l'équipe, clés d'accès. Ces chemins répondent `403` à une clé, même si une vue était
mal réglée (liste blanche dans `backend/apps/accounts/api_tokens.py`). Les adresses e-mail, téléphones et numéros
de commande sont masqués dans les réponses.

## Sécurité

| Mesure | Détail |
|---|---|
| Secret | Affiché **une seule fois** ; le serveur ne garde que son empreinte SHA-256 |
| Format | `jdh_` + identifiant (12 caractères) + `_` + secret aléatoire |
| Transport | HTTPS obligatoire (refus en HTTP, sauf en développement) |
| Durée | 30 jours à 1 an (90 par défaut), révocable à tout moment |
| Débit | 60 requêtes / minute par clé (`THROTTLE_API_TOKEN`) |
| Journal | Chaque action est enregistrée au nom « Assistant Claude (API) » ; création / révocation de clé aussi |
| Compte | Aucun mot de passe : impossible de se connecter à l'administration avec ce compte |

## Créer une clé (Propriétaire uniquement)

- **Administration** : Réglages → *Accès API (Claude Code)* → *Créer une clé* → **Copier** (une seule fois).
- **ou terminal du serveur** :
  ```
  python manage.py api_token create --name "Claude Code" --days 90
  python manage.py api_token list
  python manage.py api_token revoke jdh_XXXXXXXXXXXX
  ```

## Donner la clé à Claude Code (sans jamais la coller dans la conversation)

Sur l'ordinateur où tourne Claude Code, enregistrer la clé dans une variable d'environnement, par exemple
(PowerShell, pour l'utilisateur Windows) :
```
[Environment]::SetEnvironmentVariable("JODHUR_API_KEY", "jdh_…", "User")
```
Claude Code utilise alors `$JODHUR_API_KEY` dans ses requêtes sans voir ni afficher la valeur. Le connecteur MCP
(étape 4) utilisera la même variable.

## Mise en production

1. Sauvegarde de la base.
2. `python manage.py migrate` (migration `accounts 0003` : ajoute la table des clés et le rôle ; rien n'est supprimé).
3. `npm run build`, redémarrage du site.
