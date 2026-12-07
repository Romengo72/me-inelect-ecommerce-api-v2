from django.contrib import admin
from .models import Categorie, Produit

@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('nom',)}

@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ('nom', 'categorie', 'prix', 'stock', 'disponible')
    list_filter = ('disponible', 'categorie')
    search_fields = ['nom']
    prepopulated_fields = {'slug': ('nom',)}
# Register your models here.
