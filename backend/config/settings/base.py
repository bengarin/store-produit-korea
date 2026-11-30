"""
Réglages communs à tous les environnements.

Toute valeur sensible ou propre à une machine vient des variables d'environnement
(fichier backend/.env en local, jamais commité). Voir backend/.env.example.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # .../backend

env = environ.Env()
# Lecture d'un fichier d'environnement (les variables déjà définies dans le système priment).
# DJANGO_ENV_FILE : chemin d'un autre fichier (ex. /etc/mapetitecoree/env en production) ou « none ».
_env_file = env.str("DJANGO_ENV_FILE", default=str(BASE_DIR / ".env"))
if _env_file.lower() != "none":
    environ.Env.read_env(_env_file, overwrite=False)

APP_VERSION = "0.1.0"

SECRET_KEY = env.str("DJANGO_SECRET_KEY", default="")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

# --- Applications --------------------------------------------------------
# Pas de django.contrib.admin : l'administration sera l'interface React (/admin).
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "axes",
    "apps.core",
    "apps.accounts",
    "apps.audit",
    "apps.media_library",
    "apps.catalog",
    "apps.store_settings",
    "apps.shipping",
    "apps.customers",
    "apps.promotions",
    "apps.inventory",
    "apps.orders",
    "apps.analytics",
    "apps.themes",
    "apps.newsletter",
    "apps.blog",
    "apps.reviews",
    "apps.seo",
    "apps.notifications",
]

MIDDLEWARE = [
    # En premier : fixe REMOTE_ADDR (IP réelle) avant tout le reste.
    "apps.core.middleware.TrustedProxyMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Doit rester en dernier : bloque les comptes verrouillés.
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

# --- Base de données : MySQL uniquement ---------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": env.str("DB_NAME", default="mapetitecoree"),
        "USER": env.str("DB_USER", default=""),
        "PASSWORD": env.str("DB_PASSWORD", default=""),
        "HOST": env.str("DB_HOST", default="127.0.0.1"),
        "PORT": env.str("DB_PORT", default="3306"),
        "CONN_MAX_AGE": env.int("DB_CONN_MAX_AGE", default=60),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {
            "charset": "utf8mb4",
            # Mode strict : MySQL refuse les données tronquées au lieu de les modifier en silence.
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
            "isolation_level": "read committed",
        },
        "TEST": {"CHARSET": "utf8mb4", "COLLATION": "utf8mb4_unicode_ci"},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Utilisateurs et mots de passe --------------------------------------
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",  # refuse avant vérification si verrouillé
    "django.contrib.auth.backends.ModelBackend",
]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Sessions et CSRF (authentification admin par cookie de session) -----
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_NAME = "mpc_session"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8  # 8 h
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
CSRF_COOKIE_NAME = "mpc_csrftoken"
CSRF_COOKIE_HTTPONLY = False  # l'interface React doit lire le jeton pour l'en-tête X-CSRFToken
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_FAILURE_VIEW = "apps.core.exceptions.csrf_failure"

# --- Verrouillage après échecs de connexion (django-axes) ----------------
AXES_FAILURE_LIMIT = env.int("AXES_FAILURE_LIMIT", default=5)
AXES_COOLOFF_TIME = env.float("AXES_COOLOFF_HOURS", default=1.0)  # heures
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_USERNAME_FORM_FIELD = "email"
AXES_ENABLE_ADMIN = False
AXES_LOCKOUT_CALLABLE = "apps.accounts.views.lockout_response"
# IP = REMOTE_ADDR uniquement (fixée par TrustedProxyMiddleware) : un en-tête forgé ne change rien.
AXES_IPWARE_META_PRECEDENCE_ORDER = ("REMOTE_ADDR",)

# --- Proxy -----------------------------------------------------------------
# Nombre de proxys de confiance devant Django (0 = accès direct ; 1 = nginx ou l'hébergeur ; voir docs/PRODUCTION.md).
TRUSTED_PROXY_COUNT = env.int("TRUSTED_PROXY_COUNT", default=0)

# --- En-têtes de sécurité ------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# --- API (Django REST Framework) ----------------------------------------
REST_FRAMEWORK = {
    # Session du navigateur (+ CSRF) en premier — un visiteur non connecté reçoit 403 comme avant —, puis clé
    # d'accès de l'API « Contenu » (Claude Code, en-tête Bearer ; refus d'une clé : 401, voir api_tokens.py).
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "apps.accounts.api_tokens.ApiTokenAuthentication",
    ],
    # Par défaut TOUT est fermé : une vue publique doit le déclarer explicitement.
    "DEFAULT_PERMISSION_CLASSES": ["apps.core.permissions.IsStaffMember"],
    "DEFAULT_RENDERER_CLASSES": ["apps.accounts.api_tokens.ContentApiJSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "apps.accounts.api_tokens.ApiTokenRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env.str("THROTTLE_ANON", default="120/min"),
        "user": env.str("THROTTLE_USER", default="600/min"),
        "api_token": env.str("THROTTLE_API_TOKEN", default="60/min"),
        "login": env.str("THROTTLE_LOGIN", default="10/min"),
        # Création de commande publique : par adresse IP (le serveur limite AUSSI par téléphone).
        "orders": env.str("THROTTLE_ORDERS", default="10/hour"),
        "promo": env.str("THROTTLE_PROMO", default="30/hour"),
        "newsletter": env.str("THROTTLE_NEWSLETTER", default="10/hour"),
        # Avis sur la boutique : par adresse IP (chaque avis attend de toute façon une validation).
        "reviews": env.str("THROTTLE_REVIEWS", default="5/hour"),
        "product_reviews": env.str("THROTTLE_PRODUCT_REVIEWS", default="5/hour"),
    },
    "UNAUTHENTICATED_USER": "django.contrib.auth.models.AnonymousUser",
    # 0 = les limites de débit utilisent REMOTE_ADDR (IP réelle fixée par TrustedProxyMiddleware).
    # Sans ce réglage, DRF identifie le visiteur par X-Forwarded-For, que n'importe qui peut forger.
    "NUM_PROXIES": 0,
    # Les prix sortent en nombres JSON (129.0), comme dans le front actuel, et non en chaînes.
    "COERCE_DECIMAL_TO_STRING": False,
}

# --- Langue, fuseau horaire ---------------------------------------------
LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Casablanca"  # affichage ; stockage en UTC (USE_TZ)
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

# --- Médias (images produits) -------------------------------------------
# Développement : disque local (backend/media/, ignoré par git).
# Production : stockage externe à brancher ici (ex. django-storages S3/R2) — phase de mise en ligne.
MEDIA_URL = "/media/"
MEDIA_ROOT = env.path("MEDIA_ROOT", default=BASE_DIR / "media")
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
MEDIA_MAX_UPLOAD_BYTES = env.int("MEDIA_MAX_UPLOAD_MB", default=10) * 1024 * 1024
MEDIA_MAX_SIDE = 6000  # px : au-delà, l'image est refusée
MEDIA_STORED_MAX_SIDE = 1600  # px : taille maximale conservée après ré-encodage
FILE_UPLOAD_PERMISSIONS = 0o644

# --- Pages HTML de la boutique (référencement, apps/seo) -------------------
# Dossier du front construit (npm run build → dist/). SITE_URL : adresse publique (https://…), pour les URL canoniques.
FRONTEND_DIST_DIR = Path(env.str("FRONTEND_DIST_DIR", default=str(BASE_DIR.parent / "dist")))
SITE_URL = env.str("SITE_URL", default="")
SITE_NAME = "Jodhur"
# Politique de sécurité du contenu des pages de la boutique : scripts du site uniquement (aucun script en ligne),
# polices Google, images du site, iframe de la même origine (aperçu du thème).
# Pixel Meta (chargé seulement après consentement) : script connect.facebook.net, envois vers www.facebook.com/tr.
# Aucun script en ligne n'est autorisé.
STOREFRONT_CSP = (
    "default-src 'self'; script-src 'self' https://connect.facebook.net; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: blob: https://www.facebook.com; "
    "connect-src 'self' https://www.facebook.com https://connect.facebook.net; frame-src 'self'; "
    "frame-ancestors 'self'; base-uri 'self'; form-action 'self'; object-src 'none'"
)

# --- E-mails (apps/notifications) — UNIQUEMENT par variables d'environnement, aucun paramètre inventé ----
# Tant que EMAIL_HOST ou DEFAULT_FROM_EMAIL est vide, aucun e-mail ne part (journalisés « non envoyés »).
EMAIL_BACKEND = env.str("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env.str("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env.str("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env.str("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_USE_SSL = env.bool("EMAIL_USE_SSL", default=False)
EMAIL_TIMEOUT = env.int("EMAIL_TIMEOUT", default=10)
DEFAULT_FROM_EMAIL = env.str("DEFAULT_FROM_EMAIL", default="")
SERVER_EMAIL = DEFAULT_FROM_EMAIL or "root@localhost"
ORDER_NOTIFICATION_EMAILS = env.list("ORDER_NOTIFICATION_EMAILS", default=[])

# --- Journalisation ------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env.str("DJANGO_LOG_LEVEL", default="INFO")},
}
