# Import Shopify → Jodhur : mode d'emploi (copie de la base d'abord)

Une seule commande : `import_shopify`. Sans `--appliquer`, elle n'écrit RIEN (aperçu).
Détail champ par champ : `CORRESPONDANCE_CHAMPS.md`.

## 1. Préparer une copie de la base (PowerShell, dans `C:\workspace\store-produit-korea`)

```
git pull
mysqldump -u UTILISATEUR -p --result-file=sauvegarde_avant_import.sql NOM_DE_TA_BASE
mysql -u UTILISATEUR -p -e "CREATE DATABASE jodhur_essai CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
cmd /c "mysql -u UTILISATEUR -p jodhur_essai < sauvegarde_avant_import.sql"
cd backend
$env:DB_NAME="jodhur_essai"
python manage.py shell -c "from django.db import connection; print(connection.settings_dict['NAME'])"
```
La dernière ligne doit afficher `jodhur_essai`. Sinon : STOP.

## 2. Sur la copie : migration, aperçu, application, relance

```
python manage.py migrate
python manage.py import_shopify --rendre-visibles utiles --report apercu.md --csv apercu.csv
python manage.py import_shopify --rendre-visibles utiles --appliquer --report rapport.md --csv rapport.csv
python manage.py import_shopify --rendre-visibles utiles --report relance.md
```
- `migrate` ajoute la migration `catalog 0012` (ajout de champs et d'une table, rien n'est supprimé).
- `apercu.md` : statut final, produits bloqués (champ manquant), catégories rendues visibles, valeurs Shopify sans
  correspondance, images à télécharger, modifications Jodhur conservées, détail produit par produit.
- `relance.md` doit indiquer « déjà à jour » partout (aucun doublon).
- Les images sont téléchargées dans `backend/media/` (dossier partagé avec la vraie base : sans effet sur elle).

Vérifier la boutique de la copie : `cd ..` → `npm run build` → `cd backend` → `python manage.py runserver`.

## 3. Revenir à la vraie base

```
Remove-Item Env:DB_NAME
python manage.py shell -c "from django.db import connection; print(connection.settings_dict['NAME'])"
```

La vraie base ne sera traitée qu'après validation de l'aperçu (même commandes, sans `$env:DB_NAME`).

## Lire directement Shopify (facultatif)

Par défaut, la commande lit l'export versionné `export_shopify_complet.json`. Pour lire Shopify en direct
(lecture seule) : créer une application personnalisée Shopify avec le droit `read_products`, puis

```
$env:SHOPIFY_STORE_DOMAIN="ma-boutique.myshopify.com"
$env:SHOPIFY_ADMIN_TOKEN="(jeton, à ne jamais partager)"
python manage.py import_shopify --source shopify --export export_du_jour.json --rendre-visibles utiles --report apercu.md
```

## Bouton « Importer depuis Shopify » (Administration → Produits)

Réservé au Propriétaire et aux Administrateurs. **Ajout seulement** : un produit déjà présent dans Jodhur (même
identifiant Shopify, même identifiant URL ou même nom) est ignoré — jamais modifié, remplacé ni supprimé.

- Récupère **tous** les produits Shopify (actifs, brouillons, archivés), leurs variantes, metafields et **toutes
  leurs images** (téléchargées dans `MEDIA_ROOT`, rattachées au produit dans l'ordre Shopify).
- Actif dans Shopify → mis en ligne s'il est complet, sinon brouillon ; brouillon / archivé dans Shopify → brouillon.
- Import par lots de 2 produits : on peut l'arrêter et le reprendre ; le relancer n'ajoute que les nouveaux produits.

À configurer une fois, au choix :
- **dans l'administration** : Réglages → Import Shopify (adresse `*.myshopify.com` + clé d'accès). La clé est
  chiffrée en base (dérivée de `DJANGO_SECRET_KEY` : si cette clé du site change, ressaisir la clé Shopify) et
  n'est jamais réaffichée (seuls ses 4 derniers caractères). Propriétaire et Administrateurs uniquement.
- **ou sur le serveur** (prioritaire si présent) : variables d'environnement, puis redémarrage :
```
SHOPIFY_STORE_DOMAIN=ma-boutique.myshopify.com
SHOPIFY_ADMIN_TOKEN=(jeton d'une application personnalisée Shopify, droit read_products uniquement — à ne jamais partager)
SHOPIFY_API_VERSION=2026-01   # facultatif
```
