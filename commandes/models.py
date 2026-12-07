from django.db import models
from produits.models import Produit

class Commande(models.Model):
    """Modèle pour les commandes"""
    nom = models.CharField(max_length=100, verbose_name="Nom complet")
    email = models.EmailField(verbose_name="Email")
    adresse = models.TextField(verbose_name="Adresse de livraison")
    ville = models.CharField(max_length=100, verbose_name="Ville")
    code_postal = models.CharField(max_length=10, verbose_name="Code postal")
    date_commande = models.DateTimeField(auto_now_add=True, verbose_name="Date de commande")
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Total")
    payee = models.BooleanField(default=False, verbose_name="Payée")

    class Meta:
        verbose_name = "Commande"
        verbose_name_plural = "Commandes"
        ordering = ['-date_commande']

    def __str__(self):
        return f"Commande n°{self.id} - {self.nom}"

class LigneCommande(models.Model):
    """Modèle pour les lignes de commande"""
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='lignes', verbose_name="Commande")
    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, verbose_name="Produit")
    prix = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Prix unitaire")
    quantite = models.PositiveIntegerField(verbose_name="Quantité")

    class Meta:
        verbose_name = "Ligne de commande"
        verbose_name_plural = "Lignes de commande"

    def __str__(self):
        return f"{self.quantite} x {self.produit.nom}"
# Create your models here.
