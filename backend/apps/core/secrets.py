"""
Chiffrement des secrets enregistrés en base (ex. clé d'accès Shopify saisie dans Réglages).

- Chiffrement authentifié Fernet (AES-128-CBC + HMAC-SHA256, bibliothèque `cryptography`).
- Clé dérivée de DJANGO_SECRET_KEY : une copie de la base seule ne permet pas de lire le secret.
  Si DJANGO_SECRET_KEY change, les secrets enregistrés deviennent illisibles : il faut les ressaisir.
- Le secret en clair n'est jamais renvoyé par l'API ni écrit dans le journal d'audit.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

_CONTEXT = b"jodhur:secrets:v1:"


class SecretUnreadable(Exception):
    """Secret chiffré avec une autre DJANGO_SECRET_KEY (ou altéré) : à ressaisir."""


def _fernet() -> Fernet:
    digest = hashlib.sha256(_CONTEXT + settings.SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise SecretUnreadable("Secret illisible : il a été enregistré avec une autre clé du site.") from exc
