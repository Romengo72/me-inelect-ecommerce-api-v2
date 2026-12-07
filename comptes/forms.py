from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import Profile

class InscriptionForm(UserCreationForm):
    email = forms.EmailField(required=True, label="Adresse email")
    prenom = forms.CharField(max_length=30, required=True, label="Prénom")
    nom = forms.CharField(max_length=30, required=True, label="Nom")

    class Meta:
        model = User
        fields = ('username', 'prenom', 'nom', 'email', 'password1', 'password2')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.first_name = self.cleaned_data['prenom']
        user.last_name = self.cleaned_data['nom']
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user

class ProfilForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('adresse', 'ville', 'code_postal', 'telephone')
        widgets = {
            'adresse': forms.Textarea(attrs={'rows': 3}),
        }