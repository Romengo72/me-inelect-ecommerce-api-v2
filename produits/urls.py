from django.urls import path
from . import views

app_name = 'produits'

urlpatterns = [
    path('', views.liste_produits, name='liste'),
    path('<slug:slug>/', views.detail_produit, name='detail'),
]