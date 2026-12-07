from django.shortcuts import render, get_object_or_404
from .models import Produit
from django.db.models import Q

def liste_produits(request):
    produits = Produit.objects.filter(disponible=True)

    query = request.GET.get('q')
    if query:
        produits = produits.filter(
            Q(nom__icontains=query) |
            Q(description__icontains=query) |
            Q(categorie__nom__icontains=query)
        )

    return render(request, 'produits/liste.html', {'produits': produits})

def detail_produit(request, slug):
    produit = get_object_or_404(Produit, slug=slug, disponible=True)
    return render(request, 'produits/detail.html', {'produit': produit})

from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Produit  # Adaptez le nom du modèle
from .serializers import ProduitSerializer

@api_view(['GET'])
def api_liste_produits(request):
    produits = Produit.objects.all()
    serializer = ProduitSerializer(produits, many=True, context={'request':request})
    return Response(serializer.data)
    
# Create your views here.
