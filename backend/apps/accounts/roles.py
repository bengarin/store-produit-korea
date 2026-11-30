"""
Rôles (docs/ARCHITECTURE.md §6.2) : 5 rôles de l'équipe + le compte de service de l'API « Contenu ».
Chaque rôle = un groupe Django (migrations 0002 et 0003).
Un utilisateur a UN seul rôle.
"""

from django.db import models


class Role(models.TextChoices):
    OWNER = "owner", "Propriétaire"
    ADMIN = "admin", "Administrateur"
    ORDER_MANAGER = "order_manager", "Gestionnaire de commandes"
    CONTENT_EDITOR = "content_editor", "Éditeur de contenu"
    ANALYST = "analyst", "Analyste (lecture seule)"
    # Compte de service de l'API « Contenu » (Claude) : tout le contenu (catalogue, traductions, blog, thème,
    # médias, avis), rien d'autre (commandes, clients, réglages, comptes). Aucun mot de passe : clé d'accès seulement.
    CONTENT_MANAGER = "content_manager", "Gestionnaire de contenu (API)"


ROLE_VALUES = frozenset(Role.values)
