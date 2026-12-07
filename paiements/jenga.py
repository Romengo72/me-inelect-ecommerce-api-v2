import requests
import time
import hashlib
import hmac
import json
from django.conf import settings

class JengaPayment:
    def __init__(self):
        self.client_id = settings.JENGA_CLIENT_ID
        self.client_secret = settings.JENGA_CLIENT_SECRET
        self.base_url = settings.JENGA_API_BASE_URL

    def _get_access_token(self):
        """Obtient un token d'accès OAuth2"""
        auth_url = f"{self.base_url}oauth/token"
        payload = {
            'grant_type': 'client_credentials',
            'client_id': self.client_id,
            'client_secret': self.client_secret
        }
        response = requests.post(auth_url, data=payload)
        if response.status_code == 200:
            data = response.json()
            return data['access_token']
        else:
            raise Exception(f"Erreur token : {response.text}")

    def initiate_payment(self, order, return_url, cancel_url):
        """
        Crée une session de paiement Jenga
        """
        token = self._get_access_token()
        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
        }

        # Générer une référence unique
        reference = f"CMD-{order.id}-{int(time.time())}"

        payload = {
            "amount": str(order.total),
            "currency": "XAF",          # ou EUR, USD
            "reference": reference,
            "customer": {
                "email": order.email,
                "fullName": order.nom,
                "phoneNumber": getattr(order, 'telephone', '')
            },
            "redirectUrl": return_url,
            "cancelUrl": cancel_url,
            "description": f"Commande n°{order.id}",
            "metadata": {
                "order_id": order.id
            }
        }

        response = requests.post(
            f"{self.base_url}checkout/initialize",
            json=payload,
            headers=headers
        )

        if response.status_code == 200:
            data = response.json()
            return {
                'success': True,
                'payment_url': data.get('redirectUrl'),
                'reference': reference
            }
        else:
            return {
                'success': False,
                'error': response.text
            }