from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import Commande, LigneCommande
from produits.models import Produit
from .forms import CommandeForm
from django.contrib.auth.decorators import login_required

@login_required
def creer_commande(request):
    """Crée une commande à partir du panier"""
    panier = request.session.get('panier', {})
    
    # Vérifier si le panier est vide
    if not panier:
        messages.error(request, "Votre panier est vide.")
        return redirect('produits:liste')

    initial = {
        'nom': f"{request.user.first_name} {request.user.last_name}",
        'email': request.user.email,
        'adresse': request.user.profile.adresse,
        'ville': request.user.profile.ville,
        'code_postal': request.user.code_postal,
    }
        
    if request.method == 'POST':
        form = CommandeForm(request.POST)
        if form.is_valid():
            # Créer la commande sans l'enregistrer tout de suite
            commande = form.save(commit=False)
            
            # Calculer le total
            total = 0
            produits = Produit.objects.filter(id__in=panier.keys())
            for produit in produits:
                quantite = panier[str(produit.id)]
                total += produit.prix * quantite
            commande.total = total
            commande.save()  # Maintenant on enregistre

            # Créer les lignes de commande et mettre à jour le stock
            for produit in produits:
                quantite = panier[str(produit.id)]
                LigneCommande.objects.create(
                    commande=commande,
                    produit=produit,
                    prix=produit.prix,
                    quantite=quantite
                )
                # Mettre à jour le stock
                produit.stock -= quantite
                produit.save()

            # Vider le panier
            del request.session['panier']
            
            # Rediriger vers la page de confirmation
            return redirect('commandes:confirmation', commande_id=commande.id)
    else:
        form = CommandeForm(initial=initial)

    # Récupérer le panier pour l'afficher
    panier = request.session.get('panier', {})
    produits = Produit.objects.filter(id__in=panier.keys())
    items = []
    total = 0
    for produit in produits:
        quantite = panier[str(produit.id)]
        sous_total = produit.prix * quantite
        total += sous_total
        items.append({
            'produit': produit,
            'quantite': quantite,
            'sous_total': sous_total,
        })

    return render(request, 'commandes/creer.html', {
        'form': form,
        'items': items,
        'total': total
    })

def confirmation(request, commande_id):
    """Affiche la page de confirmation de commande"""
    commande = get_object_or_404(Commande, id=commande_id)
    return render(request, 'commandes/confirmation.html', {'commande': commande})
# Create your views here.
