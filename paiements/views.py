# paiements/views.py
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from commandes.models import Commande
from comptes.models import Profile
import requests
import uuid

# ==========================================
# 1. PAIEMENT JENGA (E-commerce - existant)
# ==========================================
def initier_paiement(request, commande_id):
    commande = get_object_or_404(Commande, id=commande_id)
    return render(request, 'paiements/initier.html', {'commande': commande})

def paiement_succes(request, commande_id):
    commande = get_object_or_404(Commande, id=commande_id)
    commande.statut = 'payee'
    commande.save()
    return render(request, 'paiements/succes.html', {'commande': commande})

def paiement_echec(request, commande_id):
    commande = get_object_or_404(Commande, id=commande_id)
    return render(request, 'paiements/echec.html', {'commande': commande})

@csrf_exempt
def webhook_jenga(request):
    if request.method == 'POST':
        return JsonResponse({"status": "success"})
    return JsonResponse({"status": "error"}, status=400)


# ==========================================
# 2. PAIEMENT CINETPAY (Généalogie)
# ==========================================
# URL officielle CinetPay (peut être surchargée par settings)
CINETPAY_API_URL = getattr(settings, 'CINETPAY_API_URL', 'https://api-checkout.cinetpay.com/v2/payment')

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def initier_paiement_genealogie(request):
    user = request.user
    
    try:
        profile, created = Profile.objects.get_or_create(user=user)
        if profile.is_genealogy_subscriber:
            return Response({"message": "Vous avez déjà accès à ce service."}, 
                            status=status.HTTP_400_BAD_REQUEST)
    except Exception:
        pass

    transaction_id = str(uuid.uuid4())
    
    payload = {
        "apikey": settings.CINETPAY_API_KEY,
        "site_id": settings.CINETPAY_SITE_ID,
        "transaction_id": transaction_id,
        "amount": 100,
        "currency": "XAF",
        "description": "Accès exclusif Espace Généalogie ME INELECT",
        "return_url": settings.CINETPAY_RETURN_URL,
        "notify_url": settings.CINETPAY_NOTIFY_URL,
        "channels": "ALL",
        "customer_name": user.username,
        "customer_email": user.email,
    }
    
    try:
        response = requests.post(CINETPAY_API_URL, json=payload, timeout=30)
        data = response.json()
        
        if data.get('code') == '201':
            return Response({"payment_url": data['data']['payment_url']}, 
                            status=status.HTTP_200_OK)
        return Response({"error": data.get('message', 'Erreur CinetPay')}, 
                        status=status.HTTP_400_BAD_REQUEST)
                        
    except requests.exceptions.ConnectionError as e:
        return Response({
            "error": "Impossible de joindre CinetPay. Vérifiez votre connexion Internet ou vos paramètres DNS."
        }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    except requests.exceptions.Timeout:
        return Response({"error": "CinetPay ne répond pas (timeout)."}, 
                        status=status.HTTP_504_GATEWAY_TIMEOUT)
    except Exception as e:
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@csrf_exempt
def cinetpay_notify(request):
    if request.method == 'POST':
        transaction_id = request.POST.get('cpm_trans_id')
        status_paiement = request.POST.get('cpm_trans_status')
        
        if status_paiement == 'ACCEPTED':
            print(f"✅ Paiement CinetPay validé pour la transaction {transaction_id}")
            return JsonResponse({"status": "success"})
            
    return JsonResponse({"status": "error"}, status=400)