# comptes/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import InscriptionForm, ProfilForm
from commandes.models import Commande

# comptes/views.py — imports à ajouter en haut
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Count
from .models import (
    Profile, SiteSettings, AdZone, PoleNews, SiteVisit, EmployeePermission
)
# ⭐ Imports nécessaires pour le Dashboard Admin
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser, AllowAny
from rest_framework.response import Response
from django.contrib.auth.models import User
from produits.models import Produit

# ==========================================
# 1. VUES EXISTANTES (HTML)
# ==========================================

def inscription(request):
    """Page d'inscription"""
    if request.method == 'POST':
        form = InscriptionForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # Connecte automatiquement après inscription
            messages.success(request, f"Bienvenue {user.first_name} !")
            return redirect('comptes:profil')
    else:
        form = InscriptionForm()
    return render(request, 'comptes/inscription.html', {'form': form})

@login_required
def profil(request):
    """Page de profil de l'utilisateur connecté"""
    # Récupérer les commandes de l'utilisateur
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
# 2. NOUVELLE VUE API (Dashboard Admin React)
# ==========================================

@api_view(['GET'])
@permission_classes([IsAdminUser])
def dashboard_stats(request):
    """Renvoie les statistiques pour le tableau de bord admin"""
    
    # 1. Nombre total d'utilisateurs
    total_users = User.objects.count()
    
    # 2. Nombre d'abonnés Généalogie
    total_genealogy = Profile.objects.filter(is_genealogy_subscriber=True).count()
    
    # 3. Nombre de produits
    total_produits = Produit.objects.count()
    
    # 4. Revenus Généalogie (100 FCFA par abonné)
    revenus_genealogy = total_genealogy * 100
    
    # 5. Liste des 5 derniers utilisateurs inscrits
    derniers_users = User.objects.order_by('-date_joined')[:5].values('username', 'email', 'date_joined')
    
    # 6. Liste des abonnés généalogie
    abonnes = Profile.objects.filter(is_genealogy_subscriber=True).select_related('user').values(
        'user__username', 'user__email', 'genealogy_payment_date'
    )

    return Response({
        "total_users": total_users,
        "total_genealogy": total_genealogy,
        "total_produits": total_produits,
        "revenus_genealogy": revenus_genealogy,
        "derniers_users": list(derniers_users),
        "abonnes": list(abonnes)
    })


# ==========================================
# ⭐ NOUVELLES VUES — Portail ME INELECT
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


# ⭐ Enrichir dashboard_stats avec visiteurs, abonnés, employés
# Remplacez la fonction dashboard_stats existante par celle-ci :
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
    visitors_week = SiteVisit.objects.filter(
        visited_at__gte=timezone.now() - timezone.timedelta(days=7)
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