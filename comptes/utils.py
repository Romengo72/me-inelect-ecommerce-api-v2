# comptes/utils.py
from django.core.cache import cache
from django.core.mail import send_mail
from django.conf import settings
from .models import AuditLog


def get_client_ip(request):
    """Récupère l'IP réelle (Cloudflare friendly)."""
    if not request:
        return None
    return (
        request.META.get('HTTP_CF_CONNECTING_IP')
        or request.META.get('REMOTE_ADDR')
        or None
    )


def log_audit(actor, target, action, field='', old_value='', new_value='', extra=None, request=None):
    """Enregistre une action dans le journal d'audit."""
    AuditLog.objects.create(
        actor=actor,
        target=target,
        action=action,
        field=field,
        old_value=str(old_value) if old_value is not None else '',
        new_value=str(new_value) if new_value is not None else '',
        extra=extra or {},
        ip_address=get_client_ip(request),
    )


def notify_role_change(user, old_role, new_role, actor):
    """Envoie un email de notification de changement de rôle."""
    if not user.email:
        return False
    try:
        send_mail(
            subject='[ME INELECT] Votre rôle a été modifié',
            message=(
                f"Bonjour {user.username},\n\n"
                f"Votre rôle sur la plateforme ME INELECT a été modifié.\n\n"
                f"  • Ancien rôle : {old_role}\n"
                f"  • Nouveau rôle : {new_role}\n\n"
                f"Modifié par : {actor.username} ({actor.email})\n\n"
                f"Vos permissions ont été mises à jour en conséquence.\n"
                f"Connectez-vous pour les vérifier : https://www.me-inelect-online.cm/login\n\n"
                f"Si vous n'êtes pas à l'origine de cette demande, contactez-nous immédiatement.\n\n"
                f"Cordialement,\nL'équipe ME INELECT"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )
        return True
    except Exception as e:
        print(f"[notify_role_change] Email non envoyé : {e}")
        return False


def check_rate_limit(user_id, limit=10, window_seconds=60):
    """
    Rate limiting simple basé sur le cache Django.
    Retourne True si l'action est autorisée, False sinon.
    """
    key = f'rate_limit:update_client:{user_id}'
    count = cache.get(key, 0)
    if count >= limit:
        return False
    cache.set(key, count + 1, window_seconds)
    return True