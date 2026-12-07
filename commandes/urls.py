from django.urls import path
from . import views

app_name = 'commandes'

urlpatterns = [
    path('creer/', views.creer_commande, name='creer'),
    path('confirmation/<int:commande_id>/', views.confirmation, name='confirmation'),
]