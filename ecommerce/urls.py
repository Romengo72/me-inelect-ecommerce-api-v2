# ecommerce/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

# ⭐ Vues API JSON pour produits
from produits.api_views import api_liste_produits, api_detail_produit

# ⭐ Vues panier pour les routes legacy (frontend shop)
from panier.views import (
    get_panier,
    api_ajouter_article,
    api_modifier_article,
    api_supprimer_article,
    fusionner_panier,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # ────────────────────────────────────────
    # API canoniques (avec préfixe /api/)
    # ────────────────────────────────────────
    path('api/produits/', api_liste_produits, name='api_produits_liste'),
    path('api/produits/<int:pk>/', api_detail_produit, name='api_produit_detail'),
    path('api/panier/', include('panier.urls')),
    path('api/comptes/', include('comptes.urls')),
    path('api/payments/', include('paiements.urls')),
    path('api/auth/', include('dj_rest_auth.urls')),
    path('api/auth/registration/', include('dj_rest_auth.registration.urls')),
    path('api/restaurant/', include('restaurant.urls')),
    
    # ────────────────────────────────────────
    # Routes LEGACY pour le frontend shop (sans /api/ préfixe)
    # ⭐ Routes explicites → pas de conflit de namespace
    # ────────────────────────────────────────
    path('panier/api/', get_panier, name='legacy_panier_get'),
    path('panier/api/ajouter/', api_ajouter_article, name='legacy_panier_ajouter'),
    path('panier/api/modifier/<int:article_id>/', api_modifier_article, name='legacy_panier_modifier'),
    path('panier/api/supprimer/<int:article_id>/', api_supprimer_article, name='legacy_panier_supprimer'),
    path('panier/api/fusion/', fusionner_panier, name='legacy_panier_fusion'),
    
    # ────────────────────────────────────────
    # Vues HTML produits (boutique Django)
    # ────────────────────────────────────────
    path('boutique/', include('produits.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)