"""API « Contenu » (Claude Code) : clés d'accès, chemins autorisés, sécurité, journal."""

import json
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.api_tokens import SERVICE_EMAIL, create_token
from apps.accounts.models import ApiToken, User
from apps.accounts.roles import Role
from apps.audit.models import AuditLog

ADMIN = "/api/v1/admin"


class BearerClient(APIClient):
    """Client « Claude Code » : clé dans l'en-tête, HTTPS (ou HTTP pour vérifier le refus), aucun jeton CSRF."""

    def __init__(self, raw, secure=True):
        super().__init__(enforce_csrf_checks=True)
        self.credentials(HTTP_AUTHORIZATION=f"Bearer {raw}")
        self.use_https = secure

    def generic(self, method, path, *args, **kwargs):
        kwargs["secure"] = self.use_https
        return super().generic(method, path, *args, **kwargs)


def bearer(raw, secure=True):
    return BearerClient(raw, secure=secure)


@pytest.fixture
def key(db):
    _token, raw = create_token("Claude Code")
    return raw


# --- Création et gestion (Propriétaire uniquement) -----------------------------------------------
@pytest.mark.django_db
def test_seul_le_proprietaire_cree_une_cle_affichee_une_seule_fois(staff):
    owner, admin = staff(Role.OWNER), staff(Role.ADMIN)
    assert admin.post(f"{ADMIN}/auth/api-tokens", {"name": "x"}, format="json").status_code == 403
    assert admin.get(f"{ADMIN}/auth/api-tokens").status_code == 403
    r = owner.post(f"{ADMIN}/auth/api-tokens", {"name": "Claude Code", "days": 30}, format="json")
    assert r.status_code == 201
    secret = r.json()["secret"]
    assert secret.startswith("jdh_") and len(secret) > 50
    listing = owner.get(f"{ADMIN}/auth/api-tokens").json()
    assert secret not in json.dumps(listing) and listing["items"][0]["state"] == "active"
    token = ApiToken.objects.get()
    assert secret not in token.key_hash and len(token.key_hash) == 64  # seule l'empreinte est stockée
    assert 29 <= (token.expires_at - timezone.now()).days <= 30
    log = AuditLog.objects.get(action="api_token.create")
    assert secret not in json.dumps(log.changes)  # jamais le secret dans le journal
    # Compte de service : rôle dédié, aucune connexion par mot de passe possible
    service = User.objects.get(email=SERVICE_EMAIL)
    assert service.role == Role.CONTENT_MANAGER and not service.has_usable_password()
    # Révocation
    assert owner.post(f"{ADMIN}/auth/api-tokens/{token.pk}/revoke").json()["state"] == "revoked"
    assert bearer(secret).get(f"{ADMIN}/products").status_code == 401


# --- Authentification ----------------------------------------------------------------------------
@pytest.mark.django_db
def test_cle_valide_invalide_expiree_et_https(key):
    assert bearer(key).get(f"{ADMIN}/products").status_code == 200
    assert bearer(key[:-2] + "zz").get(f"{ADMIN}/products").status_code == 401
    assert bearer("n-importe-quoi").get(f"{ADMIN}/products").status_code == 401
    assert bearer(key, secure=False).get(f"{ADMIN}/products").status_code == 401  # HTTPS obligatoire
    ApiToken.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    r = bearer(key).get(f"{ADMIN}/products")
    assert r.status_code == 401 and "expirée" in r.json()["error"]["message"]


@pytest.mark.django_db
def test_derniere_utilisation_enregistree(key):
    assert ApiToken.objects.get().last_used_at is None
    bearer(key).get(f"{ADMIN}/products")
    assert ApiToken.objects.get().last_used_at is not None


# --- Périmètre : contenu oui, le reste non ------------------------------------------------------
CONTENT_READS = [
    "products", "categories", "collections", "filters", "theme", "hero-slides", "blog/articles", "reviews",
    "product-reviews", "media", "auth/me",
]  # fmt: skip
FORBIDDEN = [
    "orders", "orders/export.xlsx", "customers", "inventory", "inventory/movements", "coupons", "shipping/zones",
    "shipping/cities", "settings", "analytics/report", "newsletter/subscribers", "newsletter/export",
    "notifications/emails", "auth/api-tokens", "auth/sessions/revoke", "auth/password",
]  # fmt: skip


@pytest.mark.django_db
@pytest.mark.parametrize("path", CONTENT_READS)
def test_la_cle_lit_tout_le_contenu(key, path):
    assert bearer(key).get(f"{ADMIN}/{path}").status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize("path", FORBIDDEN)
def test_la_cle_n_ouvre_ni_commandes_ni_clients_ni_reglages(key, path):
    api = bearer(key)
    assert api.get(f"{ADMIN}/{path}").status_code == 403
    assert api.post(f"{ADMIN}/{path}", {}, format="json").status_code == 403


@pytest.mark.django_db
def test_la_cle_ne_peut_pas_creer_d_autres_cles(key):
    assert bearer(key).post(f"{ADMIN}/auth/api-tokens", {"name": "x"}, format="json").status_code == 403
    assert ApiToken.objects.count() == 1


# --- Écriture : créer, modifier, publier, supprimer (sans CSRF, journalisé) ----------------------
@pytest.mark.django_db
def test_creer_modifier_supprimer_categorie_et_article_journalise(key):
    api = bearer(key)
    cat = api.post(f"{ADMIN}/categories", {"name": "Soins API", "nameAr": "عناية"}, format="json")
    assert cat.status_code == 201, cat.content
    cat_id = cat.json()["id"]
    assert api.patch(f"{ADMIN}/categories/{cat_id}", {"name": "Soins API 2"}, format="json").status_code == 200
    assert api.delete(f"{ADMIN}/categories/{cat_id}").status_code == 204
    art = api.post(f"{ADMIN}/blog/articles", {"title": "Article API", "titleAr": "مقال"}, format="json")
    assert art.status_code == 201, art.content
    art_id = art.json()["id"]
    assert api.delete(f"{ADMIN}/blog/articles/{art_id}").status_code == 204
    service = User.objects.get(email=SERVICE_EMAIL)
    assert AuditLog.objects.filter(actor=service).count() >= 4  # chaque action au nom du compte de service


@pytest.mark.django_db
def test_supprimer_un_brouillon_et_publier_un_produit(key, product):
    api = bearer(key)
    draft = product(slug="brouillon-api")
    assert api.post(f"{ADMIN}/products/{draft.pk}/status", {"status": "active"}, format="json").status_code == 200
    other = product(slug="a-supprimer")  # brouillon sans commande : suppression autorisée
    assert api.delete(f"{ADMIN}/products/{other.pk}").status_code == 204


# --- Données personnelles ------------------------------------------------------------------------
@pytest.mark.django_db
def test_emails_masques_pour_la_cle(key, staff, product):
    for slug in ("baroness-aloe-vera-gel", "some-by-mi-yuja-niacin-cream", "biovene-eye-patches"):
        product(slug=slug, status="active")  # produits cités par le thème par défaut (thème valide)
    owner = staff(Role.OWNER)
    # Une action humaine laisse l'e-mail de l'équipe dans les réponses (ex. auteur du brouillon du thème)
    state = owner.get(f"{ADMIN}/theme").json()
    saved = owner.put(
        f"{ADMIN}/theme/draft", {"data": state["draft"]["data"], "revision": state["draft"]["revision"]}, format="json"
    )
    assert saved.status_code == 200, saved.content
    seen_by_owner = json.dumps(owner.get(f"{ADMIN}/theme").json())
    seen_by_key = json.dumps(bearer(key).get(f"{ADMIN}/theme").json(), ensure_ascii=False)
    assert "@" in seen_by_owner
    assert "exemple.ma" not in seen_by_key and "[masqué]" in seen_by_key


@pytest.mark.django_db
def test_session_navigateur_inchangee(staff):
    """Sans en-tête Bearer, l'administration fonctionne exactement comme avant (session + CSRF)."""
    assert staff(Role.ADMIN).get(f"{ADMIN}/orders").status_code == 200
