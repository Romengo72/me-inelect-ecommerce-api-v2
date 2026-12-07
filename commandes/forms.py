from django import forms
from .models import Commande

class CommandeForm(forms.ModelForm):
    class Meta:
        model = Commande
        fields = ['nom', 'email', 'adresse', 'ville', 'code_postal']
        widgets = {
            'adresse': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Votre adresse complète'}),
            'nom': forms.TextInput(attrs={'placeholder': 'Jean Dupont'}),
            'email': forms.EmailInput(attrs={'placeholder': 'jean@email.com'}),
            'ville': forms.TextInput(attrs={'placeholder': 'Paris'}),
            'code_postal': forms.TextInput(attrs={'placeholder': '75001'}),
        }
        labels = {
            'nom': 'Nom complet',
            'email': 'Adresse email',
            'adresse': 'Adresse de livraison',
            'ville': 'Ville',
            'code_postal': 'Code postal',
        }