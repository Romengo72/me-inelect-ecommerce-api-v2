# ecommerce/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

# ⭐ Vues API JSON produits
from produits.api_views import api_liste_produits, api_detail_produit

urlpatterns = [
    path('admin/', admin.site.urls),

    # ────────────────────────────────────────
    # API canonical (avec /api/)
    # ────────────────────────────────────────
    path('api/produits/', api_liste_produits, name='api_produits_liste'),
    path('api/produits/<int:pk>/', api_detail_produit, name='api_produit_detail'),
    path('api/panier/', include('panier.urls')),
    path('api/comptes/', include('comptes.urls')),
    path('api/payments/', include('paiements.urls')),
    path('api/restaurant/', include('restaurant.urls')),  # ⭐ NOUVEAU
    path('api/auth/', include('dj_rest_auth.urls')),
    path('api/auth/registration/', include('dj_rest_auth.registration.urls')),

    # ────────────────────────────────────────
    # Routes LEGACY pour le frontend shop
    # (sans /api/ préfixe — pour compatibilité Me_Shop)
    # ────────────────────────────────────────
    path('panier/', include('panier.urls')),
    path('comptes/', include('comptes.urls')),
    path('paiements/', include('paiements.urls')),

    # ────────────────────────────────────────
    # Vues HTML produits (boutique Django)
    # ────────────────────────────────────────
    path('boutique/', include('produits.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)