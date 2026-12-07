from django.urls import path
from . import views

app_name = 'panier'

urlpatterns = [
    path('', views.afficher_panier, name='afficher'),
    path('ajouter/<int:produit_id>/', views.ajouter_au_panier, name='ajouter'),
    path('enlever/<int:produit_id>/', views.enlever_du_panier, name='enlever'),
    path('supprimer/<int:produit_id>/', views.supprimer_du_panier, name='supprimer'),
    path('api/', views.get_panier, name='get_panier'),
    path('api/ajouter/', views.api_ajouter_article, name='api_ajouter_article'),
    path('api/modifier/<int:article_id>/', views.api_modifier_article, name='api_modifier_article'),
    path('api/supprimer/<int:article_id>/', views.api_supprimer_article, name='api_supprimer_article'),
    path('fusion/', views.fusionner_panier, name='fusion_panier'),
]