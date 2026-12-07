from django.contrib import admin
from .models import Commande, LigneCommande

@admin.register(Commande)
class CommandeAdmin(admin.ModelAdmin):
    list_display = ('id', 'nom', 'email', 'date_commande', 'total', 'payee')
    list_filter = ('payee', 'date_commande')
    search_fields = ('nom', 'email')

@admin.register(LigneCommande)
class LigneCommandeAdmin(admin.ModelAdmin):
    list_display = ('commande', 'produit', 'quantite', 'prix')
    list_filter = ('commande',)
# Register your models here.
