import time
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from django.conf import settings
from rave_python import Rave, RaveExceptions
from commandes.models import Commande
import json
from .jenga import JengaPayment
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponse


@login_required
def initier_paiement(request, commande_id):
    commande = get_object_or_404(Commande, id=commande_id, email=request.user.email)

    if commande.payee:
        messages.warning(request, "Cette commande a déjà été payée.")
        return redirect('commandes:confirmation', commande_id=commande.id)

    jenga = JengaPayment()
    return_url = request.build_absolute_uri(reverse('paiements:succes', args=[commande.id]))
    cancel_url = request.build_absolute_uri(reverse('paiements:echec', args=[commande.id]))

    result = jenga.initiate_payment(commande, return_url, cancel_url)

    if result['success']:
        # Stocker la référence de paiement dans la session
        request.session['jenga_reference'] = result['reference']
        return redirect(result['payment_url'])
    else:
        messages.error(request, f"Erreur lors de l'initialisation du paiement : {result['error']}")
        return redirect('commandes:confirmation', commande_id=commande.id)

@login_required
def paiement_succes(request, commande_id):
    commande = get_object_or_404(Commande, id=commande_id)
    reference = request.session.get('jenga_reference')
    if reference:
        # On pourrait ici vérifier le statut du paiement via une requête API
        # Pour l'instant, on marque la commande comme payée (à sécuriser avec webhook)
        commande.payee = True
        commande.stripe_payment_intent = reference
        commande.save()
        messages.success(request, "Paiement effectué avec succès !")
        del request.session['jenga_reference']
    else:
        messages.error(request, "Référence de transaction introuvable.")
    return redirect('commandes:confirmation', commande_id=commande.id)

@login_required
def paiement_echec(request, commande_id):
    messages.error(request, "Le paiement a été annulé ou a échoué.")
    return redirect('commandes:confirmation', commande_id=commande.id)        

@csrf_exempt
def webhook_jenga(request):
    """Reçoit les notifications de paiement de Jenga"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            # Vérifier la signature (à implémenter selon doc Jenga)
            reference = data.get('reference')
            statut = data.get('status')
            if statut == 'COMPLETED':
                # Trouver la commande associée
                from commandes.models import Commande
                commande = Commande.objects.get(stripe_payment_intent=reference)
                commande.payee = True
                commande.save()
                # Enregistrer la transaction
                from .models import Transaction
                Transaction.objects.create(
                    commande=commande,
                    reference=reference,
                    statut=statut
                )
            return HttpResponse("OK", status=200)
        except Exception as e:
            return HttpResponse(f"Error: {e}", status=400)
    return HttpResponse("Method not allowed", status=405)

# Create your views here.
