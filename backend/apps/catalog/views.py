from django.db import transaction
from django.db.models import Count, Prefetch, ProtectedError, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import log_action
from apps.core.http import Conflict
from apps.store_settings.models import StoreSettings

from . import public, services
from .models import Category, Product, ProductCategory, ProductImage, ProductMarketingImage, Variant
from .permissions import CATALOG_PERMISSION, CATEGORY_PERMISSION, SHOPIFY_IMPORT_PERMISSION
from .serializers import (
    CategorySerializer,
    MarketingImageSerializer,
    ProductImageSerializer,
    ProductListSerializer,
    ProductSerializer,
    VariantSerializer,
)


# ============================== API PUBLIQUE ==============================
class PublicView(APIView):
    """Lecture seule, sans session ni CSRF ; limitée par le débit « anon »."""

    permission_classes = [AllowAny]
    authentication_classes = []


class PublicProductListView(PublicView):
    """GET /products — complet par défaut ; `?fields=card` = version allégée des listes ;
    `?fields=search` = mots des textes longs (index de recherche chargé à la demande)."""

    def get(self, request):
        items = [public.product_payload(p) for p in public.public_products_queryset()]
        fields = request.query_params.get("fields")
        if fields == "card":
            items = [public.card_payload(p) for p in items]
        elif fields == "search":
            items = [public.search_payload(p) for p in items]
        return Response({"items": items})


class PublicProductDetailView(PublicView):
    def get(self, request, slug):
        product = get_object_or_404(public.public_products_queryset(), slug=slug)
        return Response(public.product_payload(product))


class PublicCategoryListView(PublicView):
    def get(self, request):
        return Response({"items": [public.category_payload(c) for c in public.visible_categories()]})


class PublicCollectionListView(PublicView):
    """GET /api/v1/store/collections — collections visibles (`productCount` = produits en ligne, 0 si vide)."""

    def get(self, request):
        return Response({"items": public.collections_payload(include_empty=True)})


class PublicFilterListView(PublicView):
    """GET /api/v1/store/filters — groupes de filtres de la page produits (Admin → Filtres)."""

    def get(self, request):
        return Response({"items": public.filter_groups_payload()})


# =============================== API ADMIN ================================
class CategoryListCreateView(generics.ListCreateAPIView):
    serializer_class = CategorySerializer
    permission_classes = [CATEGORY_PERMISSION]
    pagination_class = None  # quelques catégories : liste complète

    def get_queryset(self):
        return Category.objects.annotate(productCount=Count("product_links"))

    def perform_create(self, serializer):
        category = serializer.save()
        log_action(
            "category.create",
            actor=self.request.user,
            target=category,
            changes={"slug": category.slug, "name": category.name},
            request=self.request,
        )


class CategoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CategorySerializer
    permission_classes = [CATEGORY_PERMISSION]
    http_method_names = ["get", "patch", "delete"]

    def get_queryset(self):
        return Category.objects.annotate(productCount=Count("product_links"))

    def perform_update(self, serializer):
        before = {k: getattr(serializer.instance, k) for k in serializer.validated_data}
        category = serializer.save()
        changes = {k: [str(v), str(getattr(category, k))] for k, v in before.items() if v != getattr(category, k)}
        log_action("category.update", actor=self.request.user, target=category, changes=changes, request=self.request)

    def perform_destroy(self, category):
        if category.children.exists():
            raise Conflict(
                "Cette catégorie contient des sous-catégories : déplacez-les ou supprimez-les d'abord.",
                "category_has_children",
            )
        try:
            with transaction.atomic():
                snapshot = {"slug": category.slug, "name": category.name}
                pk = category.pk
                category.delete()
                log_action(
                    "category.delete",
                    actor=self.request.user,
                    target_type="catalog.category",
                    target_id=pk,
                    changes=snapshot,
                    request=self.request,
                )
        except ProtectedError as exc:
            raise Conflict("Cette catégorie contient des produits : retirez-les d'abord.", "category_in_use") from exc


class ReorderSerializer(serializers.Serializer):
    ids = serializers.ListField(child=serializers.IntegerField(min_value=1), allow_empty=False, max_length=500)


class CategoryReorderView(APIView):
    permission_classes = [CATEGORY_PERMISSION]

    @transaction.atomic
    def post(self, request):
        data = ReorderSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ids = data.validated_data["ids"]
        if sorted(ids) != sorted(Category.objects.values_list("pk", flat=True)):
            raise serializers.ValidationError({"ids": ["La liste doit contenir toutes les catégories."]})
        for position, pk in enumerate(ids):
            Category.objects.filter(pk=pk).update(position=position)
        log_action("category.reorder", actor=request.user, changes={"order": ids}, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CategoryProductsSerializer(serializers.Serializer):
    productIds = serializers.ListField(child=serializers.IntegerField(min_value=1), allow_empty=True, max_length=2000)


class CategoryProductsView(APIView):
    """Produits rattachés à une catégorie : GET = liste des ids ; PUT = remplace la liste (ajouts / retraits).

    Seuls les liens de CETTE catégorie changent : les autres catégories des produits, leurs prix, stocks et
    statuts ne sont jamais touchés. Un produit en ligne garde au moins une catégorie (règle de publication).
    """

    permission_classes = [CATEGORY_PERMISSION]

    def get(self, request, pk):
        category = get_object_or_404(Category, pk=pk)
        ids = list(category.product_links.order_by("product_id").values_list("product_id", flat=True))
        return Response({"productIds": ids})

    @transaction.atomic
    def put(self, request, pk):
        category = get_object_or_404(Category.objects.select_for_update(), pk=pk)
        data = CategoryProductsSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        wanted = set(data.validated_data["productIds"])
        unknown = wanted - set(Product.objects.filter(pk__in=wanted).values_list("pk", flat=True))
        if unknown:
            raise serializers.ValidationError({"productIds": [f"Produit introuvable : {sorted(unknown)}."]})
        current = set(category.product_links.values_list("product_id", flat=True))
        removed, added = current - wanted, wanted - current
        orphans = list(
            Product.objects.filter(pk__in=removed, status=Product.Status.ACTIVE)
            .annotate(n=Count("category_links"))
            .filter(n__lte=1)
            .values_list("display_name", "name")
        )
        if orphans:
            names = ", ".join(d or n for d, n in orphans)
            raise Conflict(
                f"Un produit en ligne doit garder au moins une catégorie : {names}.", "product_needs_category"
            )
        ProductCategory.objects.filter(category=category, product_id__in=removed).delete()
        for product_id in sorted(added):
            last = ProductCategory.objects.filter(product_id=product_id).order_by("-position").first()
            ProductCategory.objects.create(
                product_id=product_id, category=category, position=(last.position + 1) if last else 0
            )
        if added or removed:
            log_action(
                "category.products",
                actor=request.user,
                target=category,
                changes={"added": sorted(added), "removed": sorted(removed)},
                request=request,
            )
        return Response({"productIds": sorted(wanted)})


def admin_products_queryset():
    return Product.objects.prefetch_related(
        "variants",
        Prefetch("images", queryset=ProductImage.objects.select_related("media")),
        Prefetch("category_links", queryset=ProductCategory.objects.select_related("category")),
        "highlights",
        Prefetch(
            "marketing_images", queryset=ProductMarketingImage.objects.only("id", "product_id", "language", "is_active")
        ),
    )


class ProductListCreateView(generics.ListCreateAPIView):
    """
    Filtres : ?status=active|draft|archived · ?category=<slug> · ?collection=<slug> · ?search=texte
    · ?ordering=position|-updated_at
    """

    permission_classes = [CATALOG_PERMISSION]
    ORDERINGS = {"position", "-position", "updated_at", "-updated_at", "name", "-name"}

    def get_serializer_class(self):
        return ProductListSerializer if self.request.method == "GET" else ProductSerializer

    def get_queryset(self):
        qs = admin_products_queryset()
        params = self.request.query_params
        if params.get("status") in Product.Status.values:
            qs = qs.filter(status=params["status"])
        if params.get("category"):
            qs = qs.filter(category_links__category__slug=params["category"])
        if params.get("collection"):
            qs = qs.filter(collections__slug=params["collection"])
        term = params.get("search", "").strip()
        if term:
            qs = qs.filter(
                Q(name__icontains=term)
                | Q(brand__icontains=term)
                | Q(supplier__icontains=term)
                | Q(shopify_handle__icontains=term)
                | Q(shopify_tags__icontains=term)
                | Q(display_name__icontains=term)
                | Q(slug__icontains=term)
                | Q(variants__sku__icontains=term)
                | Q(variants__barcode__iexact=term)
            ).distinct()
        ordering = params.get("ordering")
        return qs.order_by(ordering, "id") if ordering in self.ORDERINGS else qs

    def create(self, request, *args, **kwargs):
        serializer = ProductSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        product = serializer.save()
        return Response(
            ProductSerializer(product, context=self.get_serializer_context()).data, status=status.HTTP_201_CREATED
        )


class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProductSerializer
    permission_classes = [CATALOG_PERMISSION]
    http_method_names = ["get", "patch", "delete"]

    def get_queryset(self):
        return admin_products_queryset()

    def perform_destroy(self, product):
        services.delete_product(product, user=self.request.user, request=self.request)


class ProductPreviewView(APIView):
    """
    Aperçu d'un produit (tous statuts) AU FORMAT EXACT de l'API publique (même fonction product_payload) :
    l'administration l'affiche avec les composants de la fiche produit de la boutique.
    """

    permission_classes = [CATALOG_PERMISSION]

    def get(self, request, pk):
        product = get_object_or_404(public.public_products_queryset(statuses=Product.Status.values), pk=pk)
        labels = {c.slug: c.name for c in Category.objects.all()}
        return Response(
            {
                "product": public.product_payload(product),
                "categoryLabels": labels,
                "status": product.status,
                "activationErrors": services.activation_errors(product),
                # Réglage « commande rapide » de la boutique (le produit peut l'hériter) : aperçu fidèle du bouton.
                "quickOrderEnabled": StoreSettings.load().quick_order_enabled,
            }
        )


class ProductDuplicateView(APIView):
    """POST : copie en brouillon (textes, catégories, pictos, options, variantes, images). Jamais le stock."""

    permission_classes = [CATALOG_PERMISSION]

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        copy = services.duplicate_product(product, user=request.user, request=request)
        return Response(ProductSerializer(copy, context={"request": request}).data, status=status.HTTP_201_CREATED)


class QuickOrderBulkSerializer(serializers.Serializer):
    productIds = serializers.ListField(child=serializers.IntegerField(min_value=1), allow_empty=False, max_length=500)
    quickOrder = serializers.ChoiceField(choices=Product.QuickOrder.choices)


class ProductQuickOrderBulkView(APIView):
    """
    POST {"productIds": [..], "quickOrder": "on" | "off" | "inherit"} — action groupée de la liste des produits.
    Seul le réglage « commande rapide » change : fiches, prix, stocks et statuts ne sont jamais touchés.
    """

    permission_classes = [CATALOG_PERMISSION]

    @transaction.atomic
    def post(self, request):
        data = QuickOrderBulkSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ids = set(data.validated_data["productIds"])
        mode = data.validated_data["quickOrder"]
        found = set(Product.objects.filter(pk__in=ids).values_list("pk", flat=True))
        unknown = sorted(ids - found)
        if unknown:
            raise serializers.ValidationError({"productIds": [f"Produit introuvable : {unknown}."]})
        changed = sorted(Product.objects.filter(pk__in=ids).exclude(quick_order=mode).values_list("pk", flat=True))
        Product.objects.filter(pk__in=changed).update(quick_order=mode)
        if changed:
            log_action(
                "product.quick_order_bulk", actor=request.user, request=request,
                changes={"quickOrder": mode, "products": changed},
            )  # fmt: skip
        return Response({"updated": len(changed), "productIds": sorted(ids), "quickOrder": mode})


class ShopifyImportSerializer(serializers.Serializer):
    after = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=500)


class ShopifyImportView(APIView):
    """
    Bouton « Importer depuis Shopify » (page Produits).
    GET  → Shopify est-il configuré sur le serveur ? (domaine, jamais le jeton)
    POST {"after": curseur | null} → importe le lot suivant : AJOUT SEULEMENT (produits déjà présents ignorés),
         images téléchargées et rattachées. Réponse : résultats du lot + curseur suivant (`next`, null = terminé).
    """

    permission_classes = [SHOPIFY_IMPORT_PERMISSION]

    def get(self, request):
        from .shopify_import.admin_import import settings_status

        return Response(settings_status())

    def post(self, request):
        from .shopify_import.admin_import import ShopifyImportError, import_next

        data = ShopifyImportSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            result = import_next(data.validated_data.get("after"), actor=request.user, request=request)
        except ShopifyImportError as exc:
            raise serializers.ValidationError({"shopify": [str(exc)]}) from exc
        return Response(result)


class StatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Product.Status.choices)


class ProductStatusView(APIView):
    """POST {"status": "active"} — l'activation vérifie les conditions côté serveur."""

    permission_classes = [CATALOG_PERMISSION]

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        data = StatusSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        product = services.change_status(product, data.validated_data["status"], user=request.user, request=request)
        return Response(ProductSerializer(product, context={"request": request}).data)


class OptionInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=50)
    values = serializers.ListField(child=serializers.CharField(max_length=50), allow_empty=False, max_length=50)


class ProductOptionsView(APIView):
    """PUT [{"name": "Contenance", "values": ["50 ml", "100 ml"]}] — remplace les options."""

    permission_classes = [CATALOG_PERMISSION]

    def put(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        data = OptionInputSerializer(data=request.data, many=True)
        data.is_valid(raise_exception=True)
        services.set_options(product, data.validated_data, user=request.user, request=request)
        return Response(ProductSerializer(product, context={"request": request}).data["options"])


class VariantListCreateView(APIView):
    permission_classes = [CATALOG_PERMISSION]

    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        qs = product.variants.prefetch_related("option_values__option")
        return Response({"items": VariantSerializer(qs, many=True, context={"request": request}).data})

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        serializer = VariantSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        variant = services.save_variant(product, dict(serializer.validated_data), user=request.user, request=request)
        return Response(VariantSerializer(variant, context={"request": request}).data, status=status.HTTP_201_CREATED)


class VariantDetailView(APIView):
    permission_classes = [CATALOG_PERMISSION]

    def get_object(self, pk):
        return get_object_or_404(Variant.objects.prefetch_related("option_values__option"), pk=pk)

    def get(self, request, pk):
        return Response(VariantSerializer(self.get_object(pk), context={"request": request}).data)

    def patch(self, request, pk):
        variant = self.get_object(pk)
        serializer = VariantSerializer(variant, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        variant = services.save_variant(
            variant.product, dict(serializer.validated_data), variant=variant, user=request.user, request=request
        )
        variant = self.get_object(variant.pk)
        return Response(VariantSerializer(variant, context={"request": request}).data)

    def delete(self, request, pk):
        services.delete_variant(self.get_object(pk), user=request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductImageListCreateView(APIView):
    """GET : images du produit · POST {"mediaId", "alt", "fit", "kind", "focalPosition", "inGallery"}."""

    permission_classes = [CATALOG_PERMISSION]

    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        return Response({"items": ProductImageSerializer(product.images.select_related("media"), many=True).data})

    @transaction.atomic
    def post(self, request, pk):
        product = get_object_or_404(Product.objects.select_for_update(), pk=pk)
        serializer = ProductImageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        last = product.images.order_by("-position").values_list("position", flat=True).first()
        image = serializer.save(product=product, position=0 if last is None else last + 1)
        log_action(
            "product.image_add",
            actor=request.user,
            target=product,
            changes={"imageId": image.pk, "mediaId": image.media_id},
            request=request,
        )
        return Response(ProductImageSerializer(image).data, status=status.HTTP_201_CREATED)


class ProductImageReorderView(APIView):
    permission_classes = [CATALOG_PERMISSION]

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        data = ReorderSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        services.reorder_images(product, data.validated_data["ids"], user=request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductImageDetailView(APIView):
    permission_classes = [CATALOG_PERMISSION]

    def get_object(self, pk):
        return get_object_or_404(ProductImage.objects.select_related("media", "product"), pk=pk)

    @transaction.atomic
    def patch(self, request, pk):
        image = self.get_object(pk)
        serializer = ProductImageSerializer(image, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        image = serializer.save()
        log_action(
            "product.image_update",
            actor=request.user,
            target=image.product,
            changes={"imageId": image.pk, **request.data},
            request=request,
        )
        services.ensure_still_valid(image.product)
        return Response(ProductImageSerializer(image).data)

    def delete(self, request, pk):
        services.delete_image(self.get_object(pk), user=request.user, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Visuels marketing (séparés des photos du produit) ---------------------------------------------------
class MarketingImageListCreateView(APIView):
    """GET : visuels du produit · POST {mediaId, category, language, title, description, alt, isActive, …}."""

    permission_classes = [CATALOG_PERMISSION]

    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        qs = product.marketing_images.select_related("media")
        return Response({"items": MarketingImageSerializer(qs, many=True).data})

    @transaction.atomic
    def post(self, request, pk):
        product = get_object_or_404(Product.objects.select_for_update(), pk=pk)
        serializer = MarketingImageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        last = product.marketing_images.order_by("-position").values_list("position", flat=True).first()
        item = serializer.save(product=product, position=0 if last is None else last + 1)
        log_action(
            "product.marketing_add",
            actor=request.user,
            target=product,
            changes={"marketingImageId": item.pk, "mediaId": item.media_id, "category": item.category},
            request=request,
        )
        return Response(MarketingImageSerializer(item).data, status=status.HTTP_201_CREATED)


class MarketingImageReorderView(APIView):
    """POST {ids} : nouvel ordre d'affichage (identifiants de visuels de CE produit)."""

    permission_classes = [CATALOG_PERMISSION]

    @transaction.atomic
    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        data = ReorderSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        ids = data.validated_data["ids"]
        owned = set(product.marketing_images.filter(pk__in=ids).values_list("pk", flat=True))
        if len(set(ids)) != len(ids) or owned != set(ids):
            raise serializers.ValidationError({"ids": ["Liste invalide : visuels en double ou d'un autre produit."]})
        for position, item_id in enumerate(ids):
            ProductMarketingImage.objects.filter(pk=item_id).update(position=position)
        log_action(
            "product.marketing_reorder", actor=request.user, target=product, changes={"order": ids}, request=request
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MarketingImageDetailView(APIView):
    """
    PATCH : modifier (dont remplacer l'image via mediaId).
    DELETE : retirer le visuel (le média reste dans la bibliothèque).
    """

    permission_classes = [CATALOG_PERMISSION]

    def patch(self, request, pk):
        item = get_object_or_404(ProductMarketingImage.objects.select_related("product"), pk=pk)
        serializer = MarketingImageSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        before = {k: getattr(item, k) for k in ("media_id", "category", "language", "is_active", "authentic_confirmed")}
        item = serializer.save()
        changes = {k: [v, getattr(item, k)] for k, v in before.items() if v != getattr(item, k)}
        log_action(
            "product.marketing_update",
            actor=request.user,
            target=item.product,
            changes={"marketingImageId": item.pk, **changes},
            request=request,
        )
        return Response(MarketingImageSerializer(item).data)

    def delete(self, request, pk):
        item = get_object_or_404(ProductMarketingImage.objects.select_related("product"), pk=pk)
        product, item_id = item.product, item.pk
        item.delete()
        log_action(
            "product.marketing_delete",
            actor=request.user,
            target=product,
            changes={"marketingImageId": item_id},
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
