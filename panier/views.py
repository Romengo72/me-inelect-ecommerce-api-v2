# ============================================================
# IMPORTS
# ============================================================
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from produits.models import Produit

# Pour les vues API
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
import json

# Les nouveaux modèles
from .models import Panier, ArticlePanier

# ============================================================
# VUES HTML (conservées, utilisent toujours la session)
# ============================================================

def ajouter_au_panier(request, produit_id):
    """Ajoute un produit au panier (version HTML)"""
    produit = get_object_or_404(Produit, id=produit_id, disponible=True)
    quantite = int(request.POST.get('quantite', 1))
    panier = request.session.get('panier', {})

    if str(produit_id) in panier:
        panier[str(produit_id)] += quantite
    else:
        panier[str(produit_id)] = quantite

    # Vérification du stock
    if panier[str(produit_id)] > produit.stock:
        messages.error(request, f"Stock insuffisant. Quantité maximale : {produit.stock}")
        panier[str(produit_id)] = produit.stock

    request.session['panier'] = panier
    return redirect('panier:afficher')


def enlever_du_panier(request, produit_id):
    """Diminue la quantité d'un produit (version HTML)"""
    panier = request.session.get('panier', {})
    if str(produit_id) in panier:
        if panier[str(produit_id)] > 1:
            panier[str(produit_id)] -= 1
        else:
            del panier[str(produit_id)]
    request.session['panier'] = panier
    return redirect('panier:afficher')


def supprimer_du_panier(request, produit_id):
    """Supprime complètement un produit du panier (version HTML)"""
    panier = request.session.get('panier', {})
    if str(produit_id) in panier:
        del panier[str(produit_id)]
    request.session['panier'] = panier
    return redirect('panier:afficher')


def afficher_panier(request):
    """Affiche le contenu du panier (version HTML)"""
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

    return render(request, 'panier/afficher.html', {
        'items': items,
        'total': total
    })


# ============================================================
# FONCTION UTILITAIRE POUR LE PANIER (SESSION → MODÈLE)
# ============================================================

def get_or_create_panier(request):
    print("🟢 get_or_create_panier appelée")
    print(f"  - Utilisateur authentifié ? {request.user.is_authenticated}")
    print(f"  - session_key : {request.session.session_key}")

    if request.user.is_authenticated:
        panier, created = Panier.objects.get_or_create(user=request.user)
        print(f"  - Panier utilisateur : {panier.id}, créé ? {created}")

        session_key = request.session.session_key
        if session_key:
            try:
                panier_session = Panier.objects.get(session_key=session_key)
                print(f"  - Panier session trouvé : {panier_session.id}, articles : {panier_session.articles.count()}")
                # Fusion
                for article in panier_session.articles.all():
                    article_existant = panier.articles.filter(produit=article.produit).first()
                    if article_existant:
                        article_existant.quantite += article.quantite
                        article_existant.save()
                    else:
                        article.panier = panier
                        article.save()
                panier_session.delete()
                print("  - Fusion effectuée")
            except Panier.DoesNotExist:
                print("  - Aucun panier session trouvé")
        else:
            print("  - Pas de session_key")

        return panier
    else:
        if not request.session.session_key:
            request.session.create()
        session_key = request.session.session_key
        panier, created = Panier.objects.get_or_create(session_key=session_key)
        print(f"  - Panier anonyme : {panier.id}, créé ? {created}")
        return panier

# ... vos imports restent identiques ...

def get_panier_data(request):
    """Fonction utilitaire qui retourne les données du panier (dict)"""
    panier = get_or_create_panier(request)
    articles = panier.articles.select_related('produit').all()
    items = []
    total = 0
    for article in articles:
        sous_total = article.produit.prix * article.quantite
        total += sous_total
        items.append({
            'id': article.id,
            'produit': {
                'id': article.produit.id,
                'nom': article.produit.nom,
                'prix': str(article.produit.prix),
                'description': article.produit.description,
                'image': article.produit.image.url if article.produit.image else None,
            },
            'quantite': article.quantite,
            'total_article': str(sous_total),
        })
    return {
        'panier_id': panier.id,
        'articles': items,
        'total': str(total),
        'nombre_articles': sum(a.quantite for a in articles),
    }

@api_view(['GET'])
def get_panier(request):
    """Retourne le panier en JSON"""
    data = get_panier_data(request)
    return Response(data)

@api_view(['POST'])
def api_ajouter_article(request):
    produit_id = request.data.get('produit_id')
    quantite = int(request.data.get('quantite', 1))
    if not produit_id:
        return Response({'erreur': 'produit_id requis'}, status=status.HTTP_400_BAD_REQUEST)
    produit = get_object_or_404(Produit, id=produit_id, disponible=True)
    panier = get_or_create_panier(request)
    article, created = ArticlePanier.objects.get_or_create(
        panier=panier,
        produit=produit,
        defaults={'quantite': quantite}
    )
    if not created:
        article.quantite += quantite
        article.save()
    data = get_panier_data(request)
    return Response(data, status=status.HTTP_201_CREATED)

@api_view(['PUT'])
def api_modifier_article(request, article_id):
    quantite = request.data.get('quantite')
    if quantite is None:
        return Response({'erreur': 'quantite requis'}, status=status.HTTP_400_BAD_REQUEST)
    quantite = int(quantite)
    try:
        article = ArticlePanier.objects.get(id=article_id)
    except ArticlePanier.DoesNotExist:
        return Response({'erreur': 'Article non trouvé'}, status=status.HTTP_404_NOT_FOUND)
    if quantite <= 0:
        article.delete()
    else:
        if quantite > article.produit.stock:
            return Response({'erreur': f'Stock insuffisant. Maximum : {article.produit.stock}'}, status=status.HTTP_400_BAD_REQUEST)
        article.quantite = quantite
        article.save()
    data = get_panier_data(request)
    return Response(data)

@api_view(['DELETE'])
def api_supprimer_article(request, article_id):
    try:
        article = ArticlePanier.objects.get(id=article_id)
        article.delete()
    except ArticlePanier.DoesNotExist:
        return Response({'erreur': 'Article non trouvé'}, status=status.HTTP_404_NOT_FOUND)
    data = get_panier_data(request)
    return Response(data)


@api_view(['POST'])
def fusionner_panier(request):
    """Fusionne un panier anonyme (par son ID) dans le panier de l'utilisateur connecté."""
    panier_id = request.data.get('panier_id')
    if not panier_id:
        return Response({'erreur': 'panier_id manquant'}, status=status.HTTP_400_BAD_REQUEST)

    # Vérifier que l'utilisateur est authentifié
    if not request.user.is_authenticated:
        return Response({'erreur': 'Utilisateur non connecté'}, status=status.HTTP_401_UNAUTHORIZED)

    # Récupérer le panier anonyme
    try:
        panier_anonyme = Panier.objects.get(id=panier_id)
    except Panier.DoesNotExist:
        return Response({'erreur': 'Panier non trouvé'}, status=status.HTTP_404_NOT_FOUND)

    # Récupérer ou créer le panier de l'utilisateur
    panier_user, _ = Panier.objects.get_or_create(user=request.user)

    # Fusionner les articles
    for article in panier_anonyme.articles.all():
        article_existant = panier_user.articles.filter(produit=article.produit).first()
        if article_existant:
            article_existant.quantite += article.quantite
            article_existant.save()
        else:
            article.panier = panier_user
            article.save()

    # Supprimer le panier anonyme
    panier_anonyme.delete()

    # Retourner les données mises à jour du panier utilisateur
    data = get_panier_data(request)  # réutilise votre utilitaire
    return Response(data, status=status.HTTP_200_OK)