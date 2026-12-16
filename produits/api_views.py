# produits/api_views.py
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from .models import Produit


@api_view(['GET'])
@permission_classes([AllowAny])
def api_liste_produits(request):
    """Retourne la liste de tous les produits disponibles en JSON (public)"""
    produits = Produit.objects.filter(disponible=True)
    
    data = []
    for produit in produits:
        data.append({
            'id': produit.id,
            'nom': produit.nom,
            'prix': str(produit.prix),
            'description': produit.description,
            'image': produit.image.url if produit.image else None,
            'stock': produit.stock,
        })
    
    return Response(data)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_detail_produit(request, pk):
    """Retourne un produit spécifique en JSON"""
    try:
        produit = Produit.objects.get(id=pk, disponible=True)
    except Produit.DoesNotExist:
        return Response({'error': 'Produit introuvable'}, status=status.HTTP_404_NOT_FOUND)
    
    data = {
        'id': produit.id,
        'nom': produit.nom,
        'prix': str(produit.prix),
        'description': produit.description,
        'image': produit.image.url if produit.image else None,
        'stock': produit.stock,
    }
    
    return Response(data)