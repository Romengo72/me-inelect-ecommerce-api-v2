# comptes/adapters.py
from allauth.account.adapter import DefaultAccountAdapter
from django.conf import settings
from urllib.parse import quote


class CustomAccountAdapter(DefaultAccountAdapter):
    """
    Adapter personnalisé pour ME INELECT :
    - Redirige les liens de confirmation vers le frontend React
    - Bypass la vérification email pour les superusers et staff
    """

    def get_email_confirmation_url(self, request, emailconfirmation):
        key = emailconfirmation.key
        encoded_key = quote(key, safe='')
        frontend = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173').rstrip('/')
        return f"{frontend}/verify-email/{encoded_key}"

    def get_email_verification_redirect_url(self, email_address):
        frontend = getattr(settings, 'FRONTEND_URL', 'http://localhost:5173').rstrip('/')
        return f"{frontend}/login"

    def is_email_verified(self, request, email_address):
        # ⭐ Bypass : les superusers et staff sont toujours considérés comme vérifiés
        if email_address.user and (
            email_address.user.is_superuser or email_address.user.is_staff
        ):
            return True
        return super().is_email_verified(request, email_address)