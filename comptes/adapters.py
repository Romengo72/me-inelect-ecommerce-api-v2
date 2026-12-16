# comptes/adapters.py
from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings
from urllib.parse import quote


class CustomAccountAdapter(DefaultAccountAdapter):
    """
    Adapter personnalisé qui redirige les liens de confirmation d'email
    vers le frontend React (SPA) avec une clé correctement encodée.
    """

    def get_email_confirmation_url(self, request, emailconfirmation):
        key = emailconfirmation.key
        # ⭐ Encodage de la clé pour gérer les ':' et autres caractères spéciaux
        encoded_key = quote(key, safe='')
        frontend = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173').rstrip('/')
        return f"{frontend}/verify-email/{encoded_key}"

    def get_email_confirmation_redirect_url(self, request):
        frontend = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173').rstrip('/')
        return f"{frontend}/login"