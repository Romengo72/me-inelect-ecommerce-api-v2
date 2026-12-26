# comptes/views.py
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.models import User, Group, Permission
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Q, Sum, Count
from django.utils.crypto import get_random_string
from django.core.mail import send_mail
from django.conf import settings
from datetime import timedelta

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser, AllowAny, IsAuthenticated
from rest_framework.response import Response

from .forms import InscriptionForm, ProfilForm
from commandes.models import Commande
from produits.models import Produit
from .models import (
    Profile,
    SiteSettings,
    AdZone,
    PoleNews,
    SiteVisit,
    EmployeePermission,
    ContactMessage,
    Revenue,
    SubscriptionPlan,
    JobPosition,
)


# ==========================================
# 1. VUES HTML
# ==========================================
def inscription(request):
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
    commandes = Commande.objects.filter(email=request.user.email).order_by('-date_commande')
    if request.method == 'POST':
        form = ProfilForm(request.POST, instance=request.user.profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Votre profil a été mis à jour.")
            return redirect('comptes:profil')
    else:
        form = ProfilForm(instance=request.user.profile)
    return render(request, 'comptes/profil.html', {'form': form, 'commandes': commandes})


# ==========================================
# 2. DASHBOARD CLASSIQUE
# ==========================================
@api_view(['GET'])
@permission_classes([IsAdminUser])
def dashboard_stats(request):
    total_users = User.objects.count()
    total_genealogy = Profile.objects.filter(is_genealogy_subscriber=True).count()
    total_produits = Produit.objects.count()
    revenus_genealogy = total_genealogy * 100

    today = timezone.now().date()
    visitors_today = SiteVisit.objects.filter(
        visited_at__date=today
    ).values('ip_address').distinct().count()

    week_ago = timezone.now() - timedelta(days=7)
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
                'can_view_finances': perm.can_view_finances,
                'can_manage_orders': perm.can_manage_orders,
                'can_manage_clients': perm.can_manage_clients,
                'can_manage_messages': perm.can_manage_messages,
                'can_manage_news': perm.can_manage_news,
                'can_manage_ads': perm.can_manage_ads,
                'can_manage_ticker': perm.can_manage_ticker,
                'can_manage_employees': perm.can_manage_employees,
                'can_access_chat': perm.can_access_chat,
                'can_view_visitors': perm.can_view_visitors,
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
        'visitors': {'today': visitors_today, 'week': visitors_week, 'total': visitors_total},
        'total_employees': total_employees,
        'total_subscribers': total_subscribers,
        'employees': employes,
    })


# ==========================================
# 3. PARAMÈTRES DU SITE
# ==========================================
@api_view(['GET'])
@permission_classes([AllowAny])
def get_site_settings(request):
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
# 7. CONTACT
# ==========================================
@api_view(['POST'])
@permission_classes([AllowAny])
def submit_contact_message(request):
    data = request.data
    name = (data.get('name') or '').strip()
    email = (data.get('email') or '').strip()
    subject = (data.get('subject') or '').strip()
    message = (data.get('message') or '').strip()
    phone = (data.get('phone') or '').strip()

    if not all([name, email, subject, message]):
        return Response({'error': 'Tous les champs obligatoires doivent être remplis.'}, status=400)
    if len(message) < 10:
        return Response({'error': 'Le message doit contenir au moins 10 caractères.'}, status=400)

    ip = request.META.get('HTTP_CF_CONNECTING_IP') or request.META.get('REMOTE_ADDR')
    recent = ContactMessage.objects.filter(
        ip_address=ip,
        created_at__gte=timezone.now() - timedelta(minutes=5)
    ).count()
    if recent >= 3:
        return Response({'error': 'Trop de messages envoyés. Réessayez dans 5 minutes.'}, status=429)

    msg = ContactMessage.objects.create(
        name=name, email=email, phone=phone,
        subject=subject, message=message, ip_address=ip,
    )
    return Response({
        'status': 'ok',
        'message': 'Votre message a bien été envoyé. Nous vous répondrons sous 24h.',
        'id': msg.id,
    }, status=201)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_contact_messages(request):
    qs = ContactMessage.objects.all()
    if request.query_params.get('unread') == '1':
        qs = qs.filter(is_read=False)
    data = [{
        'id': m.id, 'name': m.name, 'email': m.email, 'phone': m.telephone,
        'subject': m.subject, 'message': m.message,
        'is_read': m.is_read, 'is_spam': m.is_spam, 'created_at': m.created_at,
    } for m in qs[:100]]
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def mark_message_read(request, message_id):
    try:
        msg = ContactMessage.objects.get(id=message_id)
    except ContactMessage.DoesNotExist:
        return Response({'error': 'Message introuvable'}, status=404)
    msg.is_read = True
    msg.read_at = timezone.now()
    msg.save()
    return Response({'status': 'ok'})


# ==========================================
# 8. RECHERCHE GLOBALE
# ==========================================
@api_view(['GET'])
@permission_classes([AllowAny])
def search_all(request):
    query = (request.query_params.get('q') or '').strip()
    if len(query) < 2:
        return Response({'query': query, 'total': 0, 'results': []})

    results = []
    news = PoleNews.objects.filter(is_published=True).filter(
        Q(title__icontains=query) | Q(content__icontains=query)
    ).distinct()[:10]
    for n in news:
        results.append({
            'type': 'news', 'id': n.id, 'title': n.title,
            'excerpt': n.content[:150] + ('...' if len(n.content) > 150 else ''),
            'url': '/#actualites', 'badge': n.get_pole_display(),
            'color': 'bg-purple-500/20 text-purple-300',
        })

    try:
        produits = Produit.objects.filter(disponible=True).filter(
            Q(nom__icontains=query) | Q(description__icontains=query)
        )[:10]
        for p in produits:
            results.append({
                'type': 'product', 'id': p.id, 'title': p.nom,
                'excerpt': (p.description or '')[:150],
                'url': 'https://shop.me-inelect-online.cm/',
                'badge': f'{p.prix} €',
                'color': 'bg-brand-red/20 text-brand-red',
                'external': True,
            })
    except ImportError:
        pass

    return Response({'query': query, 'total': len(results), 'results': results})


# ==========================================
# 9. DASHBOARD FINANCIER
# ==========================================
@api_view(['GET'])
@permission_classes([IsAdminUser])
def financial_dashboard(request):
    from restaurant.models import RestaurantOrder

    today = timezone.now().date()
    week_ago = timezone.now() - timedelta(days=7)
    month_ago = timezone.now() - timedelta(days=30)

    revenue_by_source = list(
        Revenue.objects.values('source').annotate(
            total=Sum('amount'), count=Count('id')
        ).order_by('-total')
    )

    total_all = Revenue.objects.aggregate(total=Sum('amount'))['total'] or 0
    total_today = Revenue.objects.filter(created_at__date=today).aggregate(
        total=Sum('amount'))['total'] or 0
    total_week = Revenue.objects.filter(created_at__gte=week_ago).aggregate(
        total=Sum('amount'))['total'] or 0
    total_month = Revenue.objects.filter(created_at__gte=month_ago).aggregate(
        total=Sum('amount'))['total'] or 0

    orders_total = RestaurantOrder.objects.count()
    orders_today = RestaurantOrder.objects.filter(created_at__date=today).count()
    orders_pending = RestaurantOrder.objects.filter(status='pending').count()
    orders_delivered = RestaurantOrder.objects.filter(status='delivered').count()
    orders_cancelled = RestaurantOrder.objects.filter(status='cancelled').count()
    revenue_restaurant = RestaurantOrder.objects.filter(
        status='delivered'
    ).aggregate(total=Sum('total'))['total'] or 0

    # ⭐ FIX : exclure les employés des compteurs de CLIENTS
    category_stats = []
    for cat_code, cat_label in [('simple', 'Simple'), ('premium', 'Premium'),
                                 ('vip', 'VIP'), ('legendaire', 'Légendaire')]:
        count = Profile.objects.filter(
            category=cat_code,
            is_employee=False  # ⭐ AJOUT
        ).count()
        category_stats.append({'category': cat_code, 'label': cat_label, 'count': count})

    paid_subscribers = Profile.objects.filter(
        category__in=['premium', 'vip', 'legendaire'],
        is_employee=False  # ⭐ AJOUT
    ).count()

    recent_revenues = list(
        Revenue.objects.order_by('-created_at')[:20].values(
            'id', 'source', 'amount', 'description', 'reference', 'created_at',
            'user__username'
        )
    )
    recent_orders = list(
        RestaurantOrder.objects.order_by('-created_at')[:10].values(
            'id', 'order_number', 'customer_name', 'total', 'status', 'created_at'
        )
    )

    return Response({
        'revenues': {
            'total': str(total_all),
            'today': str(total_today),
            'week': str(total_week),
            'month': str(total_month),
            'by_source': [
                {
                    'source': r['source'],
                    'label': dict(Revenue.SOURCES).get(r['source'], r['source']),
                    'total': str(r['total']),
                    'count': r['count'],
                } for r in revenue_by_source
            ],
        },
        'orders': {
            'total': orders_total, 'today': orders_today,
            'pending': orders_pending, 'delivered': orders_delivered,
            'cancelled': orders_cancelled, 'revenue': str(revenue_restaurant),
        },
        'clients': {
            'by_category': category_stats,
            'paid_subscribers': paid_subscribers,
        },
        'recent_revenues': recent_revenues,
        'recent_orders': recent_orders,
    })


# ==========================================
# 10. GESTION CLIENTS (non-employés)
# ==========================================
@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_clients_by_category(request):
    profiles = Profile.objects.filter(is_employee=False).select_related('user')
    data = []
    for p in profiles:
        data.append({
            'user_id': p.user.id,
            'username': p.user.username,
            'email': p.user.email,
            # ⭐ AJOUT : exposer le rôle pour la modale AdminDashboard
            'role': (
                'admin' if p.user.is_superuser else
                'gestionnaire' if p.user.is_staff else
                'client'
            ),
            'category': p.category,
            'category_label': p.get_category_display() if hasattr(p, 'get_category_display') else p.category,
            'can_access_genealogy': p.can_access_genealogy,
            'can_access_shop_discount': p.can_access_shop_discount,
            'can_access_legend': p.can_access_legend,
            'can_access_restaurant_discount': p.can_access_restaurant_discount,
            'restaurant_discount_percent': p.restaurant_discount_percent,
            'shop_discount_percent': p.shop_discount_percent,
            'is_genealogy_subscriber': p.is_genealogy_subscriber,
        })
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def update_client_category(request):
    user_id = request.data.get('user_id')
    category = request.data.get('category')
    role = request.data.get('role')  # ⭐ NOUVEAU
    try:
        profile = Profile.objects.get(user_id=user_id)
    except Profile.DoesNotExist:
        return Response({'error': 'Profil introuvable'}, status=404)

    if profile.is_employee:
        return Response({'error': 'Utilisez la gestion des employés.'}, status=400)

    if category in ['simple', 'premium', 'vip', 'legendaire']:
        profile.category = category

    # ⭐ NOUVEAU : gestion du rôle (client / gestionnaire / admin)
    if role:
        user = profile.user
        if role == 'admin':
            # Seul un superuser peut promouvoir admin
            if not request.user.is_superuser:
                return Response(
                    {'error': 'Seul un superuser peut promouvoir au rôle admin.'},
                    status=403
                )
            user.is_superuser = True
            user.is_staff = True
            profile.role = 'admin'
        elif role == 'gestionnaire':
            user.is_superuser = False
            user.is_staff = True
            profile.role = 'gestionnaire'
            group, _ = Group.objects.get_or_create(name='Gestionnaires')
            group.permissions.set(Permission.objects.all())
            user.groups.add(group)
        elif role == 'client':
            user.is_superuser = False
            user.is_staff = False
            profile.role = 'client'
        user.save()

    # --- Permissions granulaires existantes (inchangé) ---
    profile.can_access_genealogy = request.data.get(
        'can_access_genealogy', profile.can_access_genealogy
    )
    profile.can_access_shop_discount = request.data.get(
        'can_access_shop_discount', profile.can_access_shop_discount
    )
    profile.can_access_legend = request.data.get(
        'can_access_legend', profile.can_access_legend
    )
    profile.can_access_restaurant_discount = request.data.get(
        'can_access_restaurant_discount', profile.can_access_restaurant_discount
    )
    profile.restaurant_discount_percent = int(
        request.data.get('restaurant_discount_percent', profile.restaurant_discount_percent)
    )
    profile.shop_discount_percent = int(
        request.data.get('shop_discount_percent', profile.shop_discount_percent)
    )
    profile.save()

    return Response({
        'status': 'ok',
        'category': profile.category,
        'role': (
            'admin' if profile.user.is_superuser else
            'gestionnaire' if profile.user.is_staff else
            'client'
        ),
    })


# ==========================================
# 11. GESTION EMPLOYÉS
# ==========================================
@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_employees_permissions(request):
    users = User.objects.filter(is_staff=True, is_superuser=False)
    data = []
    for u in users:
        try:
            p = u.employee_permissions
            perms = {
                'can_view_finances': p.can_view_finances,
                'can_manage_orders': p.can_manage_orders,
                'can_manage_clients': p.can_manage_clients,
                'can_manage_messages': p.can_manage_messages,
                'can_manage_news': p.can_manage_news,
                'can_manage_ads': p.can_manage_ads,
                'can_manage_ticker': p.can_manage_ticker,
                'can_manage_employees': p.can_manage_employees,
                'can_access_chat': p.can_access_chat,
                'can_view_visitors': p.can_view_visitors,
            }
        except EmployeePermission.DoesNotExist:
            perms = None
        data.append({
            'id': u.id,
            'username': u.username,
            'email': u.email,
            'is_staff': u.is_staff,
            'permissions': perms,
        })
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def update_employee_permissions(request):
    user_id = request.data.get('user_id')
    perms = request.data.get('permissions', {})

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({'error': 'Utilisateur introuvable'}, status=404)

    if user.is_superuser:
        return Response({'error': 'Impossible de modifier un superuser'}, status=400)

    perm_obj, _ = EmployeePermission.objects.get_or_create(user=user)
    allowed_keys = [
        'can_view_finances', 'can_manage_orders', 'can_manage_clients',
        'can_manage_messages', 'can_manage_news', 'can_manage_ads',
        'can_manage_ticker', 'can_manage_employees', 'can_access_chat',
        'can_view_visitors',
    ]
    for key, value in perms.items():
        if key in allowed_keys:
            setattr(perm_obj, key, bool(value))
    perm_obj.save()

    return Response({'status': 'ok', 'user': user.username})


@api_view(['GET'])
@permission_classes([IsAdminUser])
def get_my_permissions(request):
    user = request.user
    if user.is_superuser:
        return Response({
            'is_superuser': True,
            'is_gestionnaire': False,
            'permissions': {
                'can_view_finances': True, 'can_manage_orders': True,
                'can_manage_clients': True, 'can_manage_messages': True,
                'can_manage_news': True, 'can_manage_ads': True,
                'can_manage_ticker': True, 'can_manage_employees': True,
                'can_access_chat': True, 'can_view_visitors': True,
            }
        })
    try:
        p = user.employee_permissions
    except EmployeePermission.DoesNotExist:
        p, _ = EmployeePermission.objects.get_or_create(user=user)
    return Response({
        'is_superuser': False,
        'is_gestionnaire': True,
        'permissions': {
            'can_view_finances': p.can_view_finances,
            'can_manage_orders': p.can_manage_orders,
            'can_manage_clients': p.can_manage_clients,
            'can_manage_messages': p.can_manage_messages,
            'can_manage_news': p.can_manage_news,
            'can_manage_ads': p.can_manage_ads,
            'can_manage_ticker': p.can_manage_ticker,
            'can_manage_employees': p.can_manage_employees,
            'can_access_chat': p.can_access_chat,
            'can_view_visitors': p.can_view_visitors,
        }
    })


@api_view(['POST'])
@permission_classes([IsAdminUser])
def create_employee(request):
    from allauth.account.models import EmailAddress

    data = request.data
    username = (data.get('username') or '').strip()
    email = (data.get('email') or '').strip()
    full_name = (data.get('full_name') or '').strip()
    phone = (data.get('phone') or '').strip()
    role = data.get('role', 'agent')
    position_id = data.get('position_id')
    permissions_data = data.get('permissions', {})
    password = data.get('password')

    if not username or not email:
        return Response({'error': 'Username et email obligatoires'}, status=400)
    if User.objects.filter(username=username).exists():
        return Response({'error': 'Username déjà utilisé'}, status=400)
    if User.objects.filter(email=email).exists():
        return Response({'error': 'Email déjà utilisé'}, status=400)

    if not password:
        password = get_random_string(12)

    try:
        user = User.objects.create_user(
            username=username, email=email, password=password,
            first_name=full_name,
        )
    except Exception as e:
        return Response({'error': str(e)}, status=400)

    EmailAddress.objects.create(
        user=user, email=email, verified=True, primary=True
    )

    profile, _ = Profile.objects.get_or_create(user=user)
    profile.telephone = phone
    profile.is_employee = True
    profile.category = 'simple'

    # Gestion du rôle
    if role == 'admin':
        user.is_superuser = True
        user.is_staff = True
        profile.role = 'admin'
    elif role == 'gestionnaire':
        user.is_superuser = False
        user.is_staff = True
        profile.role = 'gestionnaire'
        group, _ = Group.objects.get_or_create(name='Gestionnaires')
        group.permissions.set(Permission.objects.all())
        user.groups.add(group)
    else:
        user.is_superuser = False
        user.is_staff = False
        profile.role = 'agent'

    user.save()

    if position_id:
        try:
            profile.position = JobPosition.objects.get(id=position_id, is_active=True)
        except JobPosition.DoesNotExist:
            pass

    profile.save()

    # Permissions granulaires
    perm_obj, _ = EmployeePermission.objects.get_or_create(user=user)
    allowed_keys = [
        'can_view_finances', 'can_manage_orders', 'can_manage_clients',
        'can_manage_messages', 'can_manage_news', 'can_manage_ads',
        'can_manage_ticker', 'can_manage_employees', 'can_access_chat',
        'can_view_visitors',
    ]

    if position_id and not permissions_data:
        try:
            position = JobPosition.objects.get(id=position_id, is_active=True)
            perm_obj.can_view_finances = position.can_view_finances
            perm_obj.can_manage_orders = position.can_manage_orders
            perm_obj.can_manage_clients = position.can_manage_clients
            perm_obj.can_manage_messages = position.can_manage_messages
            perm_obj.can_manage_news = position.can_manage_news
            perm_obj.can_manage_ads = position.can_manage_ads
            perm_obj.can_manage_ticker = position.can_manage_ticker
            perm_obj.can_manage_employees = position.can_manage_employees
            perm_obj.can_access_chat = position.can_access_chat
            perm_obj.can_view_visitors = position.can_view_visitors
        except JobPosition.DoesNotExist:
            pass
    else:
        for key, value in permissions_data.items():
            if key in allowed_keys:
                setattr(perm_obj, key, bool(value))

    if role == 'agent':
        perm_obj.can_view_finances = False
        perm_obj.can_manage_orders = False
        perm_obj.can_manage_clients = False
        perm_obj.can_manage_messages = False
        perm_obj.can_manage_news = False
        perm_obj.can_manage_ads = False
        perm_obj.can_manage_ticker = False
        perm_obj.can_manage_employees = False
        perm_obj.can_view_visitors = False
        perm_obj.can_access_chat = True

    perm_obj.save()

    try:
        send_mail(
            subject='[ME INELECT] Vos identifiants employé',
            message=f"Bonjour {full_name or username},\n\n"
                    f"Votre compte employé ME INELECT a été créé.\n\n"
                    f"Identifiants :\n"
                    f"- Username : {username}\n"
                    f"- Email : {email}\n"
                    f"- Mot de passe temporaire : {password}\n\n"
                    f"Connexion : https://www.me-inelect-online.cm/login\n\n"
                    f"Cordialement,\nL'équipe ME INELECT",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=True,
        )
    except Exception as e:
        print(f"Email non envoyé : {e}")

    return Response({
        'status': 'ok',
        'user_id': user.id,
        'username': username,
        'email': email,
        'role': role,
        'password_temp': password,
        'message': f'Employé {username} créé avec succès',
    }, status=201)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_employees(request):
    employees = Profile.objects.filter(is_employee=True).select_related('user', 'position')
    data = []
    for p in employees:
        try:
            perm = p.user.employee_permissions
            permissions = {
                'can_view_finances': perm.can_view_finances,
                'can_manage_orders': perm.can_manage_orders,
                'can_manage_clients': perm.can_manage_clients,
                'can_manage_messages': perm.can_manage_messages,
                'can_manage_news': perm.can_manage_news,
                'can_manage_ads': perm.can_manage_ads,
                'can_manage_ticker': perm.can_manage_ticker,
                'can_manage_employees': perm.can_manage_employees,
                'can_access_chat': perm.can_access_chat,
                'can_view_visitors': perm.can_view_visitors,
            }
        except EmployeePermission.DoesNotExist:
            permissions = None

        data.append({
            'id': p.user.id,
            'username': p.user.username,
            'email': p.user.email,
            'full_name': p.user.get_full_name() or p.user.username,
            'phone': p.telephone or '',
            'role': (
                'admin' if p.user.is_superuser else
                'gestionnaire' if p.user.is_staff else
                'agent'
            ),
            'is_active': p.user.is_active,
            'is_superuser': p.user.is_superuser,
            'permissions': permissions,
            'created_at': p.user.date_joined,
            'position': {
                'id': p.position.id,
                'name': p.position.name,
                'service': p.position.service,
            } if p.position else None,
        })
    return Response(data)


@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def delete_employee(request, user_id):
    try:
        user = User.objects.get(id=user_id)
        profile = user.profile
    except (User.DoesNotExist, Profile.DoesNotExist):
        return Response({'error': 'Employé introuvable'}, status=404)

    if user.is_superuser:
        return Response({'error': 'Impossible de désactiver un superuser'}, status=400)
    if not profile.is_employee:
        return Response({'error': 'Cet utilisateur n\'est pas un employé'}, status=400)

    user.is_active = False
    user.is_staff = False
    user.save()
    return Response({'status': 'ok', 'message': f'{user.username} désactivé'})


# ==========================================
# 12. LISTE DES POSTES
# ==========================================
@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_positions(request):
    positions = JobPosition.objects.filter(is_active=True)
    data = []
    for p in positions:
        data.append({
            'id': p.id,
            'name': p.name,
            'service': p.service,
            'description': p.description,
            'order': p.order,
            'permissions': {
                'can_view_finances': p.can_view_finances,
                'can_manage_orders': p.can_manage_orders,
                'can_manage_clients': p.can_manage_clients,
                'can_manage_messages': p.can_manage_messages,
                'can_manage_news': p.can_manage_news,
                'can_manage_ads': p.can_manage_ads,
                'can_manage_ticker': p.can_manage_ticker,
                'can_manage_employees': p.can_manage_employees,
                'can_access_chat': p.can_access_chat,
                'can_view_visitors': p.can_view_visitors,
            },
        })
    return Response(data)


# ==========================================
# 13. INFOS UTILISATEUR CONNECTÉ
# ==========================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me_info(request):
    user = request.user
    try:
        profile = user.profile
    except Profile.DoesNotExist:
        return Response({'error': 'Profil introuvable'}, status=404)

    role = 'admin' if user.is_superuser else ('gestionnaire' if user.is_staff else ('agent' if profile.is_employee else 'client'))

    perms = {
        'can_view_finances': False, 'can_manage_orders': False,
        'can_manage_clients': False, 'can_manage_messages': False,
        'can_manage_news': False, 'can_manage_ads': False,
        'can_manage_ticker': False, 'can_manage_employees': False,
        'can_access_chat': False, 'can_view_visitors': False,
    }
    if user.is_superuser:
        perms = {k: True for k in perms}
    else:
        try:
            p = user.employee_permissions
            perms = {
                'can_view_finances': p.can_view_finances,
                'can_manage_orders': p.can_manage_orders,
                'can_manage_clients': p.can_manage_clients,
                'can_manage_messages': p.can_manage_messages,
                'can_manage_news': p.can_manage_news,
                'can_manage_ads': p.can_manage_ads,
                'can_manage_ticker': p.can_manage_ticker,
                'can_manage_employees': p.can_manage_employees,
                'can_access_chat': p.can_access_chat,
                'can_view_visitors': p.can_view_visitors,
            }
        except EmployeePermission.DoesNotExist:
            pass

    return Response({
        'pk': user.id,
        'username': user.username,
        'email': user.email,
        'is_staff': user.is_staff,
        'is_superuser': user.is_superuser,
        'is_employee': profile.is_employee,
        'role': role,
        'category': profile.category,
        'position': {
            'id': profile.position.id,
            'name': profile.position.name,
            'service': profile.position.service,
        } if profile.position else None,
        'permissions': perms,
    })

# ==========================================
# 15. LISTE DES EMPLOYÉS POUR DM
# ==========================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_employees_for_dm(request):
    """
    Retourne la liste des employés disponibles pour la messagerie privée.
    - Superuser/gestionnaire : voit tous les employés
    - Agent : voit seulement les gestionnaires et superusers
    """
    user = request.user
    try:
        profile = user.profile
    except Profile.DoesNotExist:
        return Response([])

    is_agent = not user.is_staff and profile.is_employee

    if is_agent:
        employees = User.objects.filter(
            Q(is_superuser=True) | Q(is_staff=True)
        ).exclude(id=user.id)
    else:
        employees = User.objects.filter(
            profile__is_employee=True
        ).exclude(id=user.id)

    data = []
    for emp in employees:
        try:
            p = emp.profile
            position_name = p.position.name if p.position else None
            position_service = p.position.service if p.position else None
        except Exception:
            position_name = None
            position_service = None

        data.append({
            'id': emp.id,
            'username': emp.username,
            'full_name': emp.get_full_name() or emp.username,
            'email': emp.email,
            'role': (
                'admin' if emp.is_superuser else
                'gestionnaire' if emp.is_staff else
                'agent'
            ),
            'position_name': position_name,
            'position_service': position_service,
        })
    return Response(data)


# ==========================================
# 16. SALLES ACCESSIBLES SELON LE POSTE
# ==========================================
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_rooms(request):
    """Retourne les salles de chat accessibles selon le poste de l'employé"""
    user = request.user
    try:
        profile = user.profile
    except Profile.DoesNotExist:
        return Response({
            'position_name': None,
            'position_service': None,
            'rooms': [{'id': 'general', 'label': '💬 Général', 'desc': 'Discussion générale'}],
        })

    position_service = profile.position.service if profile.position else None

    rooms = [{'id': 'general', 'label': '💬 Général', 'desc': 'Discussion générale'}]

    service_rooms = {
        'Direction': [{'id': 'direction', 'label': '👔 Direction', 'desc': 'Canal direction'}],
        'Finances': [{'id': 'finances', 'label': '💰 Finances', 'desc': 'Équipe comptable'}],
        'Restauration': [{'id': 'restaurant', 'label': '🍽️ Me_Restaurant', 'desc': 'Équipe restaurant'}],
        'Boutique': [{'id': 'shop', 'label': '🛒 Me_Shop', 'desc': 'Support boutique'}],
        'Généalogie': [{'id': 'genealogie', 'label': '🧬 Généalogie', 'desc': 'Équipe généalogie'}],
        'Moscou': [{'id': 'russie', 'label': '🇷🇺 Russie', 'desc': 'Succursale Moscou'}],
        'Logistique': [{'id': 'import_export', 'label': '🚢 Import/Export', 'desc': 'Logistique'}],
        'Formation': [{'id': 'langues', 'label': '📚 Langues', 'desc': 'Formation'}],
        'Voyage': [{'id': 'voyage', 'label': '✈️ Voyage', 'desc': 'Procédures voyage'}],
    }

    if position_service and position_service in service_rooms:
        rooms.extend(service_rooms[position_service])

    if user.is_superuser:
        for r in service_rooms.values():
            rooms.extend(r)

    seen = set()
    unique_rooms = []
    for r in rooms:
        if r['id'] not in seen:
            seen.add(r['id'])
            unique_rooms.append(r)

    return Response({
        'position_name': profile.position.name if profile.position else None,
        'position_service': position_service,
        'rooms': unique_rooms,
    })

  # ==========================================
# 17. DÉTAILS COMPLETS D'UN CLIENT
# ==========================================
@api_view(['GET'])
@permission_classes([IsAdminUser])
def client_details(request, user_id):
    """Retourne tous les détails d'un client : profil, commandes, dépenses, activité"""
    try:
        user = User.objects.get(id=user_id)
        profile = user.profile
    except (User.DoesNotExist, Profile.DoesNotExist):
        return Response({'error': 'Client introuvable'}, status=404)

    # Commandes restaurant
    from restaurant.models import RestaurantOrder
    orders = RestaurantOrder.objects.filter(customer_email=user.email).order_by('-created_at')
    orders_count = orders.count()
    orders_delivered = orders.filter(status='delivered').count()
    orders_total = sum(float(o.total) for o in orders)

    # Revenus associés
    revenues = Revenue.objects.filter(user=user).order_by('-created_at')
    total_revenue = sum(float(r.amount) for r in revenues)

    # Derniers inscrits (activité)
    from django.utils import timezone
    from datetime import timedelta
    last_7_days = timezone.now() - timedelta(days=7)
    recent_activity = orders.filter(created_at__gte=last_7_days).count()

    data = {
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'full_name': user.get_full_name() or user.username,
            'date_joined': user.date_joined,
            'is_active': user.is_active,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
        },
        'profile': {
            'phone': profile.telephone or '',
            'address': profile.adresse or '',
            'city': profile.ville or '',
            'postal_code': profile.code_postal or '',
            'category': profile.category,
            'category_label': profile.get_category_display() if hasattr(profile, 'get_category_display') else profile.category,
            'can_access_genealogy': profile.can_access_genealogy,
            'can_access_shop_discount': profile.can_access_shop_discount,
            'can_access_legend': profile.can_access_legend,
            'can_access_restaurant_discount': profile.can_access_restaurant_discount,
            'restaurant_discount_percent': profile.restaurant_discount_percent,
            'shop_discount_percent': profile.shop_discount_percent,
            'is_genealogy_subscriber': profile.is_genealogy_subscriber,
            'genealogy_payment_date': profile.genealogy_payment_date,
        },
        'stats': {
            'orders_count': orders_count,
            'orders_delivered': orders_delivered,
            'orders_total_spent': str(orders_total),
            'revenue_total': str(total_revenue),
            'recent_activity_7d': recent_activity,
        },
        'recent_orders': [
            {
                'order_number': o.order_number,
                'total': str(o.total),
                'status': o.status,
                'status_display': o.get_status_display(),
                'created_at': o.created_at,
                'items_count': o.items.count(),
            }
            for o in orders[:10]
        ],
        'recent_revenues': [
            {
                'source': r.source,
                'source_label': r.get_source_display(),
                'amount': str(r.amount),
                'description': r.description,
                'created_at': r.created_at,
            }
            for r in revenues[:10]
        ],
    }

@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_audit_logs(request):
    """Liste les 200 dernieres entrees d'audit (superuser uniquement)."""
    if not request.user.is_superuser:
        return Response({'error': 'Superuser requis'}, status=403)
    from .models import AuditLog
    qs = AuditLog.objects.select_related('actor', 'target').order_by('-created_at')[:200]
    return Response([{
        'id': a.id,
        'actor': a.actor.username if a.actor else '-',
        'target': a.target.username if a.target else '-',
        'action': a.action,
        'action_label': a.get_action_display(),
        'field': a.field,
        'old_value': a.old_value,
        'new_value': a.new_value,
        'ip_address': a.ip_address,
        'created_at': a.created_at,
    } for a in qs])

# ==========================================
# 18. MODIFIER UN EMPLOYÉ
# ==========================================
@api_view(['POST'])
@permission_classes([IsAdminUser])
def update_employee(request, user_id):
    """Met à jour les informations d'un employé."""
    try:
        user = User.objects.get(id=user_id)
        profile = user.profile
    except (User.DoesNotExist, Profile.DoesNotExist):
        return Response({'error': 'Employé introuvable'}, status=404)

    if not profile.is_employee:
        return Response({'error': "Cet utilisateur n'est pas un employé"}, status=400)

    data = request.data

    # ⭐ Username (validation unicité)
    if 'username' in data:
        new_username = (data['username'] or '').strip()
        if not new_username:
            return Response({'error': "Username ne peut pas être vide"}, status=400)
        if new_username != user.username and User.objects.filter(username=new_username).exists():
            return Response({'error': 'Username déjà utilisé'}, status=400)
        user.username = new_username

    # ⭐ Email
    if 'email' in data:
        new_email = (data['email'] or '').strip()
        if not new_email:
            return Response({'error': "Email ne peut pas être vide"}, status=400)
        if new_email != user.email and User.objects.filter(email=new_email).exists():
            return Response({'error': 'Email déjà utilisé'}, status=400)
        user.email = new_email

    if 'full_name' in data:
        user.first_name = (data['full_name'] or '').strip()

    # ⭐ Rôle
    role = data.get('role')
    if role is not None:
        if role not in ('admin', 'gestionnaire', 'agent'):
            return Response({'error': f"Rôle invalide : '{role}'"}, status=400)
        if role == 'admin' and not request.user.is_superuser:
            return Response({'error': 'Seul un superuser peut promouvoir admin'}, status=403)
        if role == 'admin':
            user.is_superuser = True; user.is_staff = True; profile.role = 'admin'
        elif role == 'gestionnaire':
            user.is_superuser = False; user.is_staff = True; profile.role = 'gestionnaire'
            group, _ = Group.objects.get_or_create(name='Gestionnaires')
            user.groups.add(group)
        else:
            user.is_superuser = False; user.is_staff = False; profile.role = 'agent'
            try:
                group = Group.objects.get(name='Gestionnaires')
                user.groups.remove(group)
            except Group.DoesNotExist:
                pass

    user.save()

    # ⭐ Profil
    if 'phone' in data:
        profile.telephone = (data['phone'] or '').strip()
    if 'position_id' in data:
        try:
            if data['position_id']:
                profile.position = JobPosition.objects.get(id=data['position_id'], is_active=True)
            else:
                profile.position = None
        except JobPosition.DoesNotExist:
            pass
    profile.save()

    # ⭐ Permissions
    if 'permissions' in data and isinstance(data['permissions'], dict):
        perm_obj, _ = EmployeePermission.objects.get_or_create(user=user)
        allowed = ['can_view_finances', 'can_manage_orders', 'can_manage_clients',
                   'can_manage_messages', 'can_manage_news', 'can_manage_ads',
                   'can_manage_ticker', 'can_manage_employees', 'can_access_chat',
                   'can_view_visitors']
        for key, val in data['permissions'].items():
            if key in allowed:
                setattr(perm_obj, key, bool(val))
        perm_obj.save()

    return Response({
        'status': 'ok',
        'user_id': user.id,
        'username': user.username,
        'email': user.email,
        'message': f'{user.username} mis à jour',
    })


# ==========================================
# 19. SUSPENDRE / RÉACTIVER UN EMPLOYÉ
# ==========================================
@api_view(['POST'])
@permission_classes([IsAdminUser])
def toggle_employee_active(request, user_id):
    """Suspend ou réactive un employé (réversible)."""
    try:
        user = User.objects.get(id=user_id)
        profile = user.profile
    except (User.DoesNotExist, Profile.DoesNotExist):
        return Response({'error': 'Employé introuvable'}, status=404)

    if not profile.is_employee:
        return Response({'error': "Cet utilisateur n'est pas un employé"}, status=400)

    if user.is_superuser:
        return Response({'error': 'Impossible de suspendre un superuser'}, status=400)

    user.is_active = not user.is_active
    user.save()

    return Response({
        'status': 'ok',
        'is_active': user.is_active,
        'message': f"{user.username} {'réactivé' if user.is_active else 'suspendu'}",
    })
    
    return Response(data) 