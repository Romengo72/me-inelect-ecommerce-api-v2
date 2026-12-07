from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import InscriptionForm, ProfilForm
from commandes.models import Commande

def inscription(request):
    """Page d'inscription"""
    if request.method == 'POST':
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # Connecte automatiquement après inscription
            messages.success(request, f"Bienvenue {user.first_name} !")
            return redirect('comptes:profil')
    else:
        form = InscriptionForm()
    return render(request, 'comptes/inscription.html', {'form': form})

@login_required
def profil(request):
    """Page de profil de l'utilisateur connecté"""
    # Récupérer les commandes de l'utilisateur
    commandes = Commande.objects.filter(email=request.user.email).order_by('-date_commande')
    
    if request.method == 'POST':
        form = ProfilForm(request.POST, instance=request.user.profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Votre profil a été mis à jour.")
            return redirect('comptes:profil')
    else:
        form = ProfilForm(instance=request.user.profile)
    
    context = {
        'form': form,
        'commandes': commandes,
    }
    return render(request, 'comptes/profil.html', context)

# Create your views here.
