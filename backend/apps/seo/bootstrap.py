"""
Données de démarrage jointes à chaque page de la boutique (P1 de l'audit) : produits en version « carte »
(`GET /products?fields=card`), fiche complète du produit affiché (`GET /products/<slug>`, page produit
seulement), catégories, filtres, configuration et thème publiés. L'application les lit tout de suite, sans
attendre 5 allers-retours réseau avant le premier affichage.
Rien de privé : uniquement ce que les API publiques renvoient déjà.
"""

import json

from apps.catalog import public as catalog
from apps.orders.public import store_config_payload
from apps.themes import services as themes


def full_products() -> list:
    return [catalog.product_payload(p) for p in catalog.public_products_queryset()]


def store_data(products: list | None = None, detail: dict | None = None) -> dict:
    """`products` : version « carte » (listes, recherche par nom, panier) ; `detail` : fiche complète du
    produit affiché (page produit seulement). Les textes longs des autres produits ne sont jamais joints."""
    theme = themes.public_theme_payload()
    if products is None:
        products = full_products()
    data = {
        "products": [catalog.card_payload(p) for p in products],
        "categories": [catalog.category_payload(c) for c in catalog.visible_categories()],
        "filters": catalog.filter_groups_payload(),
        "collections": catalog.collections_payload(include_empty=True),
        "config": store_config_payload(),
        "theme": theme,
    }
    if detail is not None:
        data["product"] = detail
    return data


def data_script(data: dict) -> str:
    """Bloc de données JSON (non exécuté) ; < > & échappés : impossible de fermer la balise depuis le contenu."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f'<script id="mpc-data" type="application/json">{text}</script>'
