from django.urls import path
from . import views

app_name = 'paiements'

urlpatterns = [
    path('initier/<int:commande_id>/', views.initier_paiement, name='initier'),
    path('succes/<int:commande_id>/', views.paiement_succes, name='succes'),
    path('echec/<int:commande_id>/', views.paiement_echec, name='echec'),
    path('webhook/', views.webhook_jenga, name='webhook'),
]