from django.db import models


class StoreSettings(models.Model):
    """Réglages uniques de la boutique (une seule ligne, id = 1)."""

    # Clé fixe (pas d'auto-incrément) : MySQL peut alors garantir une seule ligne via la contrainte.
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    brand_name = models.CharField("nom de la boutique", max_length=100, default="Ma Petite Corée")
    whatsapp_number = models.CharField("numéro WhatsApp (international, chiffres seuls)", max_length=20, blank=True)
    contact_email = models.EmailField("e-mail de contact", blank=True)
    contact_phone = models.CharField("téléphone de contact", max_length=20, blank=True)
    # Mentions légales des factures — [À VÉRIFIER avec un comptable]
    legal_name = models.CharField("raison sociale", max_length=150, blank=True)
    legal_address = models.TextField("adresse", blank=True)
    ice = models.CharField("ICE", max_length=20, blank=True)
    rc = models.CharField("RC", max_length=30, blank=True)
    if_number = models.CharField("IF", max_length=30, blank=True)
    patente = models.CharField("taxe professionnelle (patente)", max_length=30, blank=True)
    invoice_footer = models.CharField("pied de facture", max_length=255, blank=True)
    invoice_prefix = models.CharField("préfixe des factures", max_length=10, default="FAC")
    # TVA : NULL = non renseignée (aucun taux n'est supposé). Les prix du site sont TOUJOURS TTC (prix payé).
    vat_rate = models.DecimalField("taux de TVA (%)", max_digits=5, decimal_places=2, null=True, blank=True)

    # Configuration de livraison (choisie dans l'administration). « Par zone » = tarifs des zones de livraison
    # (fonctionnement d'origine, valeur par défaut : aucun montant n'est inventé à l'installation).
    class DeliveryMode(models.TextChoices):
        ZONES = "zones", "Tarifs des zones de livraison"
        FREE = "free", "Livraison gratuite"
        PAID = "paid", "Livraison payante (montant unique)"

    delivery_mode = models.CharField(
        "mode de livraison", max_length=10, choices=DeliveryMode.choices, default=DeliveryMode.ZONES
    )
    delivery_fee = models.DecimalField(
        "frais de livraison (DH, mode payant)", max_digits=10, decimal_places=2, null=True, blank=True
    )
    max_qty_per_line = models.PositiveSmallIntegerField("quantité max. par produit", default=20)
    max_orders_per_phone_per_hour = models.PositiveSmallIntegerField(
        "commandes max. par téléphone et par heure", default=5
    )
    # Commande rapide (formulaire court sur la fiche produit) : désactivée tant que l'admin ne l'active pas.
    quick_order_enabled = models.BooleanField("commande rapide activée", default=False)
    # Import Shopify (bouton de la page Produits) : adresse *.myshopify.com et clé d'accès en lecture seule.
    # La clé est CHIFFRÉE (apps.core.secrets) et jamais renvoyée par l'API. Les variables d'environnement du
    # serveur (SHOPIFY_STORE_DOMAIN / SHOPIFY_ADMIN_TOKEN), si elles existent, restent prioritaires.
    shopify_store_domain = models.CharField("boutique Shopify (*.myshopify.com)", max_length=255, blank=True)
    shopify_admin_token_encrypted = models.TextField("clé d'accès Shopify (chiffrée)", blank=True, editable=False)
    shopify_admin_token_hint = models.CharField("4 derniers caractères de la clé", max_length=4, blank=True,
                                                editable=False)  # fmt: skip
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "réglages de la boutique"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="store_settings_singleton"),
            models.CheckConstraint(
                condition=models.Q(delivery_fee__isnull=True) | models.Q(delivery_fee__gte=0),
                name="store_delivery_fee_gte_0",
            ),
            # Mode payant : un montant strictement positif est obligatoire.
            models.CheckConstraint(
                condition=~models.Q(delivery_mode="paid") | models.Q(delivery_fee__gt=0),
                name="store_paid_delivery_has_fee",
            ),
        ]

    def __str__(self):
        return self.brand_name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "StoreSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
