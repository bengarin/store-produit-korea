"""
Import Shopify lancé depuis l'administration (bouton « Importer depuis Shopify » de la page Produits).

- Lit Shopify en LECTURE SEULE (API Admin GraphQL, variables SHOPIFY_STORE_DOMAIN / SHOPIFY_ADMIN_TOKEN /
  SHOPIFY_API_VERSION du serveur) : TOUS les produits (actifs, brouillons, archivés).
- AJOUT SEULEMENT : un produit déjà présent dans Jodhur (même identifiant Shopify, même identifiant URL ou même
  nom) est ignoré — jamais modifié, remplacé ni supprimé.
- Chaque nouveau produit est créé avec ses variantes, ses metafields et TOUTES ses images (téléchargées dans le
  stockage du projet, rattachées au produit dans l'ordre Shopify ; image de variante reliée à sa variante).
  Mêmes règles que la commande `import_shopify` (voir CORRESPONDANCE_CHAMPS.md).
- Statut : un produit actif dans Shopify est mis en ligne s'il remplit les conditions d'activation, sinon il
  reste en brouillon ; un produit brouillon ou archivé dans Shopify est toujours créé en brouillon.
- Traitement par petits lots (un appel = quelques produits) : aucune requête web trop longue, et l'import peut
  être repris à tout moment (curseur) sans créer de doublon.
"""

import os

from apps.audit.services import log_action
from apps.catalog.management.commands import import_shopify as cmd_module

from . import source as src

PAGE_SIZE = 2  # produits par appel (images comprises) : reste sous le délai du serveur web
NOT_IMPORTED = {
    cmd_module.UPDATE: "déjà présent (relié à Shopify) — non modifié",
    cmd_module.LINK: "déjà présent (même identifiant URL ou même nom) — non modifié",
    cmd_module.DUP: "déjà présent (doublon possible) — non modifié",
}


class ShopifyImportError(Exception):
    pass


def settings_status() -> dict:
    domain = os.environ.get("SHOPIFY_STORE_DOMAIN", "")
    token = os.environ.get("SHOPIFY_ADMIN_TOKEN", "")
    try:
        src.check_credentials(domain, token)
    except src.SourceError as exc:
        return {"configured": False, "shop": domain or None, "message": str(exc)}
    return {"configured": True, "shop": domain, "message": ""}


def _command():
    command = cmd_module.Command()
    command.apply = True
    command.with_images = True
    command.download_timeout = 15
    command.download_attempts = 2
    return command


def _options() -> dict:
    d = cmd_module.DEFAULTS
    return {
        "base_precedente": str(d["base_precedente"]),
        "nouvelles_categories": str(d["nouvelles_categories"]),
        "correspondances": str(d["correspondances"]),
        "categories_produits": str(d["categories_produits"]),
    }


def import_next(after: str | None, *, actor=None, request=None) -> dict:
    """Importe le lot suivant. Renvoie les résultats du lot et le curseur du lot suivant (None = terminé)."""
    env = os.environ
    try:
        nodes, following = src.fetch_page(
            env.get("SHOPIFY_STORE_DOMAIN", ""),
            env.get("SHOPIFY_ADMIN_TOKEN", ""),
            env.get("SHOPIFY_API_VERSION", src.DEFAULT_API_VERSION),
            first=PAGE_SIZE,
            after=after or None,
            query=None,  # tous les statuts
        )
    except src.SourceError as exc:
        raise ShopifyImportError(str(exc)) from exc

    products = [src.normalize(n) for n in nodes]
    command = _command()
    try:
        command.prepare(_options(), products)
    except cmd_module.CommandError as exc:
        raise ShopifyImportError(str(exc)) from exc

    items, created = [], []
    for p in products:
        row = command._plan(p)
        item = {"shopifyId": p["id"], "title": p["title"], "shopifyStatus": p["status"], "images": 0, "notes": []}
        if row["action"] != cmd_module.CREATED:
            item.update(outcome="skipped", message=NOT_IMPORTED.get(row["action"], "non importé"),
                        localSlug=row.get("local") or None)  # fmt: skip
            items.append(item)
            continue
        if p["status"] != "ACTIVE":
            row["keep_draft"] = True
        command._apply(p, row)
        product = row.get("product")
        if row["result"] == "échec" or product is None:
            item.update(outcome="failed", message="échec de la création", notes=row["notes"][-3:])
        else:
            created.append(product.pk)
            item.update(
                outcome="created",
                message=row["result"],
                productId=product.pk,
                slug=product.slug,
                status=product.status,
                images=product.images.count(),
                imagesExpected=len(p["images"]),
                notes=[n for n in row["notes"] if "image" in n or "erreur" in n][:3],
                blocked=row["blocked"][:3],
            )
        items.append(item)
    if created:
        log_action(
            "product.import_shopify_admin", actor=actor, request=request, target_type="catalog.product",
            changes={"created": created, "count": len(created)},
        )  # fmt: skip
    return {"items": items, "next": following, "done": following is None}
