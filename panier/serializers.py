from rest_framework import serializers
from .models import ArticlePanier, Panier
from produits.serializers import ProduitSerializer  # Pour afficher les détails du produit

class ArticlePanierSerializer(serializers.ModelSerializer):
    produit = ProduitSerializer(read_only=True)  # Inclut les infos du produit
    produit_id = serializers.IntegerField(write_only=True)  # Pour ajouter un produit par ID
    total_article = serializers.SerializerMethodField()  # Prix * Quantité

    class Meta:
        model = ArticlePanier
        fields = ['id', 'produit', 'produit_id', 'quantite', 'total_article']

    def get_total_article(self, obj):
        return obj.produit.prix * obj.quantite