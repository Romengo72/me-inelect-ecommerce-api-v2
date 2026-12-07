from django.db import models
from commandes.models import Commande

class Transaction(models.Model):
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='transactions')
    reference = models.CharField(max_length=255)
    statut = models.CharField(max_length=50, default='PENDING')
    date = models.DateTimeField(auto_now_add=True)
    
# Create your models here.
