"""
API « Contenu » pour Claude Code : clés d'accès (en-tête `Authorization: Bearer jdh_…`).

Sécurité (docs/API_CONTENU.md) :
- le secret n'est jamais enregistré (empreinte SHA-256 seulement) et n'est affiché qu'une fois ;
- une clé appartient au compte de service « Gestionnaire de contenu (API) » : les permissions habituelles de
  chaque vue s'appliquent, et l'historique (AuditLog) enregistre ce compte comme auteur ;
- la clé n'ouvre QUE les chemins du contenu (liste ci-dessous) : commandes, clients, stock, réglages, codes promo,
  livraison, statistiques, newsletter, e-mails et comptes restent fermés, même si une vue était mal réglée ;
- HTTPS obligatoire (sauf en développement), expiration, révocation, débit limité (THROTTLE_API_TOKEN) ;
- les adresses e-mail sont retirées des réponses (ContentApiJSONRenderer).
"""

import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication
from rest_framework.renderers import JSONRenderer
from rest_framework.throttling import SimpleRateThrottle

from .models import ApiToken, User
from .roles import Role

TOKEN_RE = re.compile(r"^jdh_([A-Za-z0-9]{12})_([A-Za-z0-9_-]{43})$")
ADMIN_PREFIX = "/api/v1/admin/"
# Chemins du CONTENU ouverts à une clé (relatifs à /api/v1/admin/). Tout le reste est refusé (403).
ALLOWED_PATHS = re.compile(
    r"^(?:"
    r"auth/me"
    r"|products(?:/.*)?"
    r"|variants/\d+"
    r"|product-images/\d+"
    r"|marketing-images/\d+"
    r"|media(?:/\d+)?"
    r"|categories(?:/.*)?"
    r"|collections(?:/.*)?"
    r"|filters(?:/.*)?"
    r"|filter-options/\d+"
    r"|theme(?:/.*)?"
    r"|hero-slides(?:/.*)?"
    r"|blog/articles(?:/\d+)?"
    r"|reviews(?:/\d+)?"
    r"|product-reviews(?:/\d+)?"
    r")/?$"
)
SERVICE_EMAIL = "assistant-claude@api.invalid"
SERVICE_NAME = ("Assistant", "Claude (API)")
DEFAULT_DAYS = 90
MAX_DAYS = 365
REDACTED_KEYS = {"email", "actorEmail", "phone", "orderNumber"}


class ApiKeyRefused(exceptions.AuthenticationFailed):
    keep_message = True  # « clé expirée », « HTTPS obligatoire »… : le message est conservé dans la réponse
    force_status = 401  # toujours 401 + WWW-Authenticate: Bearer (la session, 1re méthode, donnerait 403)


class OutOfScope(exceptions.PermissionDenied):
    keep_message = True


def _digest(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def service_user() -> User:
    """Compte de service de l'API (créé au besoin) : rôle Gestionnaire de contenu, AUCUN mot de passe utilisable."""
    user, created = User.objects.get_or_create(
        email=SERVICE_EMAIL, defaults={"first_name": SERVICE_NAME[0], "last_name": SERVICE_NAME[1]}
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password", "updated_at"])
    if user.role != Role.CONTENT_MANAGER or not user.is_active:
        user.is_active = True
        user.save(update_fields=["is_active", "updated_at"])
        user.set_role(Role.CONTENT_MANAGER)
    return user


@transaction.atomic
def create_token(name: str, *, days: int = DEFAULT_DAYS, created_by=None) -> tuple[ApiToken, str]:
    """Crée une clé et renvoie (objet, secret en clair). Le secret n'est jamais stocké ni journalisé."""
    days = max(1, min(int(days), MAX_DAYS))
    while True:
        prefix = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789") for _ in range(12))
        if not ApiToken.objects.filter(prefix=prefix).exists():
            break
    raw = f"jdh_{prefix}_{secrets.token_urlsafe(32)}"
    token = ApiToken.objects.create(
        user=service_user(),
        name=(name or "Claude Code").strip()[:80],
        prefix=prefix,
        key_hash=_digest(raw),
        expires_at=timezone.now() + timedelta(days=days),
        created_by=created_by if getattr(created_by, "is_authenticated", False) else None,
    )
    return token, raw


def revoke_token(token: ApiToken) -> bool:
    if token.revoked_at is not None:
        return False
    token.revoked_at = timezone.now()
    token.save(update_fields=["revoked_at"])
    return True


def token_payload(token: ApiToken) -> dict:
    now = timezone.now()
    state = "revoked" if token.revoked_at else ("expired" if token.expires_at <= now else "active")
    return {
        "id": token.pk,
        "name": token.name,
        "prefix": f"jdh_{token.prefix}_…",
        "state": state,
        "createdAt": token.created_at.isoformat(),
        "createdBy": token.created_by.full_name or token.created_by.email if token.created_by else None,
        "expiresAt": token.expires_at.isoformat(),
        "lastUsedAt": token.last_used_at.isoformat() if token.last_used_at else None,
        "revokedAt": token.revoked_at.isoformat() if token.revoked_at else None,
    }


class ApiTokenAuthentication(BaseAuthentication):
    """`Authorization: Bearer jdh_…`. Sans cet en-tête : on laisse la session (navigateur) s'en charger."""

    keyword = "Bearer"

    def authenticate(self, request):
        header = request.META.get("HTTP_AUTHORIZATION", "")
        if not header.startswith(f"{self.keyword} "):
            return None
        raw = header[len(self.keyword) + 1 :].strip()
        match = TOKEN_RE.match(raw)
        if not match:
            raise ApiKeyRefused("Clé d'accès invalide.")
        if not request.is_secure() and not settings.DEBUG:
            raise ApiKeyRefused("Clé d'accès refusée : connexion HTTPS obligatoire.")
        token = ApiToken.objects.select_related("user").filter(prefix=match.group(1)).first()
        if token is None or not hmac.compare_digest(token.key_hash, _digest(raw)):
            raise ApiKeyRefused("Clé d'accès invalide.")
        if token.revoked_at is not None:
            raise ApiKeyRefused("Clé d'accès révoquée.")
        if token.expires_at <= timezone.now():
            raise ApiKeyRefused("Clé d'accès expirée : créez-en une nouvelle.")
        user = token.user
        if not user.is_active or user.role != Role.CONTENT_MANAGER:
            raise ApiKeyRefused("Compte de l'API désactivé.")
        path = request.path
        relative = path[len(ADMIN_PREFIX) :] if path.startswith(ADMIN_PREFIX) else None
        if relative is None or not ALLOWED_PATHS.match(relative):
            raise OutOfScope("Cette clé donne accès au contenu du site uniquement.")
        now = timezone.now()
        if token.last_used_at is None or now - token.last_used_at > timedelta(minutes=1):
            ApiToken.objects.filter(pk=token.pk).update(last_used_at=now)
        return user, token

    def authenticate_header(self, request):
        return f'{self.keyword} realm="api"'


class ApiTokenRateThrottle(SimpleRateThrottle):
    """Débit propre à chaque clé (THROTTLE_API_TOKEN, 60/min par défaut). Sans clé : ne s'applique pas."""

    scope = "api_token"

    def get_cache_key(self, request, view):
        if not isinstance(request.auth, ApiToken):
            return None
        return self.cache_format % {"scope": self.scope, "ident": request.auth.pk}


EMAIL_VALUE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _redact(value):
    """Champs personnels (e-mail, téléphone, n° de commande) et toute valeur qui EST une adresse e-mail
    (ex. auteur sans nom → e-mail). Les textes qui contiennent une adresse parmi d'autres mots sont gardés."""
    if isinstance(value, dict):
        return {k: ("[masqué]" if k in REDACTED_KEYS and v else _redact(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(v) for v in value]
    if isinstance(value, str) and EMAIL_VALUE.match(value):
        return "[masqué]"
    return value


class ContentApiJSONRenderer(JSONRenderer):
    """Réponses JSON habituelles ; pour une clé d'API, e-mails / téléphones / n° de commande masqués."""

    def render(self, data, accepted_media_type=None, renderer_context=None):
        request = (renderer_context or {}).get("request")
        if request is not None and isinstance(getattr(request, "auth", None), ApiToken):
            data = _redact(data)
        return super().render(data, accepted_media_type, renderer_context)
