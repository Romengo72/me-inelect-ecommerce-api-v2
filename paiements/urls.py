# paiements/urls.py
from django.urls import path
from . import views

app_name = 'paiements'

urlpatterns = [
    # --- ROUTES JENGA (E-commerce) ---
    path('initier/<int:commande_id>/', views.initier_paiement, name='initier'),
    path('succes/<int:commande_id>/', views.paiement_succes, name='succes'),
    path('echec/<int:commande_id>/', views.paiement_echec, name='echec'),
    path('webhook/', views.webhook_jenga, name='webhook'),

    # --- ROUTES CINETPAY (Généalogie ME INELECT) ---
    path('init-genealogy/', views.initier_paiement_genealogie, name='init_genealogy_payment'),
    path('notify/', views.cinetpay_notify, name='cinetpay_notify'),
]