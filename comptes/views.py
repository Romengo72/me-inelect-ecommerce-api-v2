# comptes/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import InscriptionForm, ProfilForm
from commandes.models import Commande

# ⭐ Imports nécessaires pour le Dashboard Admin
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from django.contrib.auth.models import User
from .models import Profile
from produits.models import Produit

# ==========================================
# 1. VUES EXISTANTES (HTML)
# ==========================================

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

# ==========================================
# 2. NOUVELLE VUE API (Dashboard Admin React)
# ==========================================

@api_view(['GET'])
@permission_classes([IsAdminUser])
def dashboard_stats(request):
    """Renvoie les statistiques pour le tableau de bord admin"""
    
    # 1. Nombre total d'utilisateurs
    total_users = User.objects.count()
    
    # 2. Nombre d'abonnés Généalogie
    total_genealogy = Profile.objects.filter(is_genealogy_subscriber=True).count()
    
    # 3. Nombre de produits
    total_produits = Produit.objects.count()
    
    # 4. Revenus Généalogie (100 FCFA par abonné)
    revenus_genealogy = total_genealogy * 100
    
    # 5. Liste des 5 derniers utilisateurs inscrits
    derniers_users = User.objects.order_by('-date_joined')[:5].values('username', 'email', 'date_joined')
    
    # 6. Liste des abonnés généalogie
    abonnes = Profile.objects.filter(is_genealogy_subscriber=True).select_related('user').values(
        'user__username', 'user__email', 'genealogy_payment_date'
    )

    return Response({
        "total_users": total_users,
        "total_genealogy": total_genealogy,
        "total_produits": total_produits,
        "revenus_genealogy": revenus_genealogy,
        "derniers_users": list(derniers_users),
        "abonnes": list(abonnes)
    })