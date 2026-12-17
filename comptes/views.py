# comptes/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.utils import timezone
from django.db import models
from django.db.models import Q
from comptes.models import ContactMessage  # si pas déjà importé

# ⭐ Imports DRF
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser, AllowAny  # ⭐ AllowAny ajouté
from rest_framework.response import Response

# ⭐ Imports locaux
from .forms import InscriptionForm, ProfilForm
from commandes.models import Commande
from produits.models import Produit
from .models import (
    Profile, SiteSettings, AdZone, PoleNews, SiteVisit, EmployeePermission
)


# ==========================================
# 1. VUES EXISTANTES (HTML)
# ==========================================

def inscription(request):
    """Page d'inscription"""
    if request.method == 'POST':
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Bienvenue {user.first_name} !")
            return redirect('comptes:profil')
    else:
        form = InscriptionForm()
    return render(request, 'comptes/inscription.html', {'form': form})


@login_required
def profil(request):
    """Page de profil de l'utilisateur connecté"""
    commandes = Commande.objects.filter(email=request.user.email).order_by('-date_commande')

    if request.method == 'POST':
        form = ProfilForm(request.POST, instance=request.user.profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Votre profil a été mis à jour.")
            return redirect('comptes:profil')
    else:
        form = ProfilForm(instance=request.user.profile)

    context = {
        'form': form,
        'commandes': commandes,
    }
    return render(request, 'comptes/profil.html', context)


# ==========================================
# 2. DASHBOARD ADMIN (API)
# ==========================================

@api_view(['GET'])
@permission_classes([IsAdminUser])
def dashboard_stats(request):
    """Statistiques complètes pour le dashboard admin"""
    total_users = User.objects.count()
    total_genealogy = Profile.objects.filter(is_genealogy_subscriber=True).count()
    total_produits = Produit.objects.count()
    revenus_genealogy = total_genealogy * 100

    today = timezone.now().date()
    visitors_today = SiteVisit.objects.filter(
        visited_at__date=today
    ).values('ip_address').distinct().count()

    week_ago = timezone.now() - timezone.timedelta(days=7)
    visitors_week = SiteVisit.objects.filter(
        visited_at__gte=week_ago
    ).values('ip_address').distinct().count()

    visitors_total = SiteVisit.objects.values('ip_address').distinct().count()

    total_employees = User.objects.filter(is_staff=True).count()
    total_subscribers = Profile.objects.filter(is_genealogy_subscriber=True).count()

    derniers_users = User.objects.order_by('-date_joined')[:5].values(
        'username', 'email', 'date_joined'
    )
    abonnes = Profile.objects.filter(
        is_genealogy_subscriber=True
    ).select_related('user').values(
        'user__username', 'user__email', 'genealogy_payment_date'
    )

    employes = []
    for emp in User.objects.filter(is_staff=True):
        try:
            perm = EmployeePermission.objects.get(user=emp)
            perms = {
                'can_access_chat': perm.can_access_chat,
                'can_manage_news': perm.can_manage_news,
                'can_manage_ads': perm.can_manage_ads,
                'can_manage_ticker': perm.can_manage_ticker,
                'can_view_visitors': perm.can_view_visitors,
                'can_manage_employees': perm.can_manage_employees,
            }
        except EmployeePermission.DoesNotExist:
            perms = None
        employes.append({
            'id': emp.id,
            'username': emp.username,
            'email': emp.email,
            'is_superuser': emp.is_superuser,
            'permissions': perms,
        })

    return Response({
        'total_users': total_users,
        'total_genealogy': total_genealogy,
        'total_produits': total_produits,
        'revenus_genealogy': revenus_genealogy,
        'derniers_users': list(derniers_users),
        'abonnes': list(abonnes),
        'visitors': {
            'today': visitors_today,
            'week': visitors_week,
            'total': visitors_total,
        },
        'total_employees': total_employees,
        'total_subscribers': total_subscribers,
        'employees': employes,
    })


# ==========================================
# 3. PARAMÈTRES DU SITE (ticker)
# ==========================================

@api_view(['GET'])
@permission_classes([AllowAny])
def get_site_settings(request):
    """Retourne les paramètres du site (ticker, etc.)"""
    settings_obj, _ = SiteSettings.objects.get_or_create(id=1)
    return Response({
        'ticker_enabled': settings_obj.ticker_enabled,
        'ticker_text': settings_obj.ticker_text,
        'ticker_speed': settings_obj.ticker_speed,
    })


# ==========================================
# 4. ZONES PUBLICITAIRES
# ==========================================

@api_view(['GET'])
@permission_classes([AllowAny])
def get_ad_zones(request):
    """Retourne les zones publicitaires actives"""
    position = request.query_params.get('position')
    qs = AdZone.objects.filter(is_active=True)
    if position:
        qs = qs.filter(position=position)

    data = []
    for ad in qs:
        data.append({
            'id': ad.id,
            'title': ad.title,
            'subtitle': ad.subtitle,
            'link_url': ad.link_url,
            'image': request.build_absolute_uri(ad.image.url) if ad.image else None,
            'background_color': ad.background_color,
            'text_color': ad.text_color,
            'position': ad.position,
            'annonceur_name': ad.annonceur_name,
        })
    return Response(data)


# ==========================================
# 5. ACTUALITÉS PAR PÔLE
# ==========================================

@api_view(['GET'])
@permission_classes([AllowAny])
def get_pole_news(request):
    """Retourne les actualités des pôles (admin-managed)"""
    pole = request.query_params.get('pole')
    limit = int(request.query_params.get('limit', 6))
    qs = PoleNews.objects.filter(is_published=True)
    if pole:
        qs = qs.filter(pole=pole)

    data = []
    for news in qs[:limit]:
        data.append({
            'id': news.id,
            'pole': news.pole,
            'pole_label': news.get_pole_display(),
            'title': news.title,
            'content': news.content,
            'image': request.build_absolute_uri(news.image.url) if news.image else None,
            'published_at': news.published_at,
        })
    return Response(data)


# ==========================================
# 6. TRACKING VISITEURS
# ==========================================

@csrf_exempt
def track_visit(request):
    """Enregistre une visite (appelé par le frontend)"""
    if request.method == 'POST':
        try:
            import json
            body = json.loads(request.body) if request.body else {}
            ip = request.META.get('HTTP_CF_CONNECTING_IP') or request.META.get('REMOTE_ADDR', '')
            user_agent = request.META.get('HTTP_USER_AGENT', '')[:500]
            path = body.get('path', '/')[:500]

            SiteVisit.objects.create(
                ip_address=ip or '0.0.0.0',
                user_agent=user_agent,
                path=path,
            )
            return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error'}, status=405)


# ==========================================
# 7. PERMISSIONS DES EMPLOYÉS
# ==========================================

@api_view(['POST'])
@permission_classes([IsAdminUser])
def update_employee_permissions(request):
    """Met à jour les permissions d'un employé"""
    user_id = request.data.get('user_id')
    perms = request.data.get('permissions', {})

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'Utilisateur introuvable'}, status=404)

    perm_obj, _ = EmployeePermission.objects.get_or_create(user=user)
    allowed_keys = [
        'can_access_chat', 'can_manage_news', 'can_manage_ads',
        'can_manage_ticker', 'can_view_visitors', 'can_manage_employees',
    ]
    for key, value in perms.items():
        if key in allowed_keys:
            setattr(perm_obj, key, bool(value))
    perm_obj.save()

    return Response({'status': 'ok', 'user': user.username})


# ==========================================
# 8. FORMULAIRE DE CONTACT
# ==========================================

@api_view(['POST'])
@permission_classes([AllowAny])
def submit_contact_message(request):
    """Enregistre un message de contact"""
    data = request.data
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip()
    subject = (data.get('subject') or '').strip()
    message = (data.get('message') or '').strip()
    phone = (data.get('phone') or '').strip()

    if not all([name, email, subject, message]):
        return Response(
            {'error': 'Tous les champs obligatoires doivent être remplis.'},
            status=400
        )

    if len(message) < 10:
        return Response(
            {'error': 'Le message doit contenir au moins 10 caractères.'},
            status=400
        )

    # Anti-spam basique (IP flood)
    ip = request.META.get('HTTP_CF_CONNECTING_IP') or request.META.get('REMOTE_ADDR')
    recent = ContactMessage.objects.filter(
        ip_address=ip,
        created_at__gte=timezone.now() - timezone.timedelta(minutes=5)
    ).count()
    if recent >= 3:
        return Response(
            {'error': 'Trop de messages envoyés. Réessayez dans 5 minutes.'},
            status=429
        )

    msg = ContactMessage.objects.create(
        name=name,
        email=email,
        phone=phone,
        subject=subject,
        message=message,
        ip_address=ip,
    )

    return Response({
        'status': 'ok',
        'message': 'Votre message a bien été envoyé. Nous vous répondrons sous 24h.',
        'id': msg.id,
    }, status=201)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_contact_messages(request):
    """Liste les messages (admin uniquement)"""
    qs = ContactMessage.objects.all()
    if request.query_params.get('unread') == '1':
        qs = qs.filter(is_read=False)

    data = []
    for m in qs[:100]:
        data.append({
            'id': m.id,
            'name': m.name,
            'email': m.email,
            'phone': m.phone,
            'subject': m.subject,
            'message': m.message,
            'is_read': m.is_read,
            'is_spam': m.is_spam,
            'created_at': m.created_at,
        })
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def mark_message_read(request, message_id):
    """Marque un message comme lu"""
    try:
        msg = ContactMessage.objects.get(id=message_id)
    except ContactMessage.DoesNotExist:
        return Response({'error': 'Message introuvable'}, status=404)

    msg.is_read = True
    msg.read_at = timezone.now()
    msg.save()
    return Response({'status': 'ok'})


# ==========================================
# 9. MOTEUR DE RECHERCHE
# ==========================================

@api_view(['GET'])
@permission_classes([AllowAny])
def search_all(request):
    """Recherche globale : actualités + produits"""
    query = (request.query_params.get('q') or '').strip()
    if len(query) < 2:
        return Response({'query': query, 'total': 0, 'results': []})

    results = []

    # 1. Recherche dans les actualités des pôles
    news = PoleNews.objects.filter(is_published=True).filter(
        Q(title__icontains=query) | Q(content__icontains=query)
    ).distinct()[:10]

    for n in news:
        results.append({
            'type': 'news',
            'id': n.id,
            'title': n.title,
            'excerpt': n.content[:150] + ('...' if len(n.content) > 150 else ''),
            'url': '/#actualites',
            'badge': n.get_pole_display(),
            'color': 'bg-purple-500/20 text-purple-300',
        })

    # 2. Recherche dans les produits du shop
    try:
        from produits.models import Produit
        produits = Produit.objects.filter(disponible=True).filter(
            Q(nom__icontains=query) | Q(description__icontains=query)
        )[:10]

        for p in produits:
            results.append({
                'type': 'product',
                'id': p.id,
                'title': p.nom,
                'excerpt': (p.description or '')[:150],
                'url': 'https://shop.me-inelect-online.cm/',
                'badge': f'{p.prix} €',
                'color': 'bg-brand-red/20 text-brand-red',
                'external': True,
            })
    except ImportError:
        pass

    return Response({
        'query': query,
        'total': len(results),
        'results': results,
    })
    