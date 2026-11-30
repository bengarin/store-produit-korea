"""
Clés d'accès de l'API « Contenu » (Claude Code), depuis le terminal du serveur — Propriétaire uniquement.

    python manage.py api_token create --name "Claude Code" --days 90   # affiche la clé UNE SEULE FOIS
    python manage.py api_token list
    python manage.py api_token revoke <identifiant>                   # ex. jdh_AbC123xyz789 (début de la clé)

La clé donne accès au CONTENU uniquement (catalogue, traductions, blog, thème, médias, avis) : jamais aux
commandes, clients, réglages ni comptes. Ne la collez jamais dans une conversation ni dans un fichier versionné.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.api_tokens import DEFAULT_DAYS, MAX_DAYS, create_token, revoke_token
from apps.accounts.models import ApiToken
from apps.audit.services import log_action


class Command(BaseCommand):
    help = "Crée, liste ou révoque les clés d'accès de l'API « Contenu » (Claude Code)."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="action", required=True)
        create = sub.add_parser("create", help="Crée une clé (affichée une seule fois).")
        create.add_argument("--name", default="Claude Code")
        create.add_argument("--days", type=int, default=DEFAULT_DAYS, help=f"Validité en jours (1 à {MAX_DAYS}).")
        sub.add_parser("list", help="Liste les clés (jamais le secret).")
        revoke = sub.add_parser("revoke", help="Révoque une clé.")
        revoke.add_argument("prefix", help="Début de la clé : jdh_XXXXXXXXXXXX (ou les 12 caractères seuls).")

    def handle(self, *args, **opts):
        if opts["action"] == "create":
            if not 1 <= opts["days"] <= MAX_DAYS:
                raise CommandError(f"--days doit être compris entre 1 et {MAX_DAYS}.")
            token, raw = create_token(opts["name"], days=opts["days"])
            log_action("api_token.create", target=token, changes={"name": token.name, "prefix": token.prefix,
                       "expiresAt": token.expires_at.isoformat(), "source": "terminal"})  # fmt: skip
            self.stdout.write(
                self.style.SUCCESS(f"Clé « {token.name} » créée, valable jusqu'au {token.expires_at:%d/%m/%Y}.")
            )
            self.stdout.write("Copiez-la maintenant : elle ne sera plus jamais affichée.\n")
            self.stdout.write(raw)
            return
        if opts["action"] == "list":
            rows = ApiToken.objects.all()
            if not rows:
                self.stdout.write("Aucune clé.")
            for t in rows:
                state = "révoquée" if t.revoked_at else ("active" if t.is_active else "expirée")
                used = f"{t.last_used_at:%d/%m/%Y %H:%M}" if t.last_used_at else "jamais"
                self.stdout.write(f"jdh_{t.prefix}  {state:9}  « {t.name} »  expire le {t.expires_at:%d/%m/%Y}"
                                  f"  dernière utilisation : {used}")  # fmt: skip
            return
        prefix = opts["prefix"].removeprefix("jdh_").split("_")[0]
        token = ApiToken.objects.filter(prefix=prefix).first()
        if token is None:
            raise CommandError("Clé introuvable.")
        if revoke_token(token):
            log_action("api_token.revoke", target=token, changes={"name": token.name, "prefix": token.prefix,
                       "source": "terminal"})  # fmt: skip
            self.stdout.write(self.style.SUCCESS(f"Clé jdh_{token.prefix} révoquée."))
        else:
            self.stdout.write("Cette clé était déjà révoquée.")
