# restaurant/views.py
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Sum
from .models import MenuCategory, MenuItem, RestaurantOrder, RestaurantOrderItem
from comptes.models import Profile, Revenue
import random
import string


# ==========================================
# HELPERS
# ==========================================
def get_client_category_and_discount(request):
    """Retourne (catégorie, remise_restaurant_%) de l'utilisateur connecté."""
    category = 'simple'
    discount = 0
    if request.user.is_authenticated:
        try:
            profile = request.user.profile
            category = profile.category or 'simple'
            discount = int(profile.restaurant_discount_percent or 0)
        except Exception:
            pass
    return category, discount


def generate_order_number():
    """Génère un numéro de commande unique de type R123456"""
    while True:
        number = 'R' + ''.join(random.choices(string.digits, k=6))
        if not RestaurantOrder.objects.filter(order_number=number).exists():
            return number


# ==========================================
# 1. MENU (public)
# ==========================================
@api_view(['GET'])
@permission_classes([AllowAny])
def get_menu(request):
    client_category, discount_percent = get_client_category_and_discount(request)

    categories = MenuCategory.objects.filter(is_active=True).prefetch_related('items')
    data = []
    for cat in categories:
        items = cat.items.filter(is_available=True)
        data.append({
            'id': cat.id,
            'name': cat.name,
            'description': cat.description,
            'icon': cat.icon,
            'items': [{
                'id': item.id,
                'name': item.name,
                'description': item.description,
                'price': str(item.get_price_for_category(client_category)),
                'base_price': str(item.price),
                'image': request.build_absolute_uri(item.image.url) if item.image else None,
                'is_featured': item.is_featured,
                'preparation_time': item.preparation_time,
            } for item in items]
        })

    return Response({
        'client_category': client_category,
        'restaurant_discount_percent': discount_percent,
        'categories': data,
    })


# ==========================================
# 2. CRÉER UNE COMMANDE (⭐ AUTHENTIFICATION REQUISE)
# ==========================================
@api_view(['POST'])
@permission_classes([IsAuthenticated])  # ⭐ Changement clé : AllowAny → IsAuthenticated
def create_order(request):
    """
    Crée une commande. EXIGE une authentification (utilisateur connecté).
    Le nom/email du client sont pré-remplis depuis le compte connecté.
    """
    data = request.data
    items = data.get('items', [])

    if not items:
        return Response({'error': 'Panier vide'}, status=status.HTTP_400_BAD_REQUEST)

    # ⭐ Utilise les infos du compte par défaut, mais accepte les overrides
    name = (data.get('customer_name') or request.user.get_full_name() or request.user.username).strip()
    phone = (data.get('customer_phone') or '').strip()
    email = (data.get('customer_email') or request.user.email or '').strip()

    if not name or not phone:
        return Response(
            {'error': 'Nom et téléphone obligatoires'},
            status=status.HTTP_400_BAD_REQUEST
        )

    delivery_type = data.get('delivery_type', 'delivery')
    if delivery_type == 'delivery' and not (data.get('address') or '').strip():
        return Response(
            {'error': 'Adresse obligatoire pour la livraison'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # ⭐ Catégorie & remise du client connecté
    client_category, discount_percent = get_client_category_and_discount(request)

    # ⭐ Calcul des totaux
    subtotal = 0
    order_items_data = []
    for item_data in items:
        try:
            menu_item = MenuItem.objects.get(id=item_data['menu_item_id'], is_available=True)
        except MenuItem.DoesNotExist:
            return Response(
                {'error': f'Plat introuvable: {item_data["menu_item_id"]}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        qty = max(1, int(item_data.get('quantity', 1)))
        unit_price = menu_item.get_price_for_category(client_category)
        item_subtotal = unit_price * qty
        subtotal += item_subtotal
        order_items_data.append({
            'menu_item': menu_item,
            'quantity': qty,
            'unit_price': unit_price,
            'subtotal': item_subtotal,
        })

    if discount_percent > 0:
        subtotal = subtotal * (100 - discount_percent) / 100

    delivery_fee = 1000 if delivery_type == 'delivery' else 0
    total = subtotal + delivery_fee

    # ⭐ Créer la commande liée au user
    order_number = generate_order_number()
    order = RestaurantOrder.objects.create(
        order_number=order_number,
        customer_name=name,
        customer_phone=phone,
        customer_email=email,
        delivery_type=delivery_type,
        address=data.get('address', ''),
        table_number=data.get('table_number', ''),
        payment_method=data.get('payment_method', 'cash'),
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total=total,
        notes=data.get('notes', ''),
    )

    for item_data in order_items_data:
        RestaurantOrderItem.objects.create(order=order, **item_data)

    # ⭐ Journal des revenus
    Revenue.objects.create(
        source='restaurant',
        amount=total,
        description=f'Commande restaurant #{order_number} ({client_category})',
        reference=order_number,
        user=request.user,
    )

    return Response({
        'status': 'ok',
        'order_number': order.order_number,
        'order_id': order.id,
        'total': str(order.total),
        'client_category': client_category,
        'discount_applied_percent': discount_percent,
        'message': f'Commande #{order.order_number} créée avec succès !',
    }, status=status.HTTP_201_CREATED)


# ==========================================
# 3. SUIVI DE COMMANDE (public — lookup par n°)
# ==========================================
@api_view(['GET'])
@permission_classes([AllowAny])
def get_order_status(request, order_number):
    order = get_object_or_404(RestaurantOrder, order_number=order_number)
    return Response({
        'order_number': order.order_number,
        'status': order.status,
        'status_display': order.get_status_display(),
        'total': str(order.total),
        'created_at': order.created_at,
        'updated_at': order.updated_at,
        'customer_name': order.customer_name,
        'delivery_type': order.delivery_type,
        'delivery_type_display': order.get_delivery_type_display(),
    })


# ==========================================
# 4. LISTE DES COMMANDES (admin)
# ==========================================
@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_orders(request):
    qs = RestaurantOrder.objects.all().prefetch_related('items__menu_item')
    status_filter = request.query_params.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)
    limit = int(request.query_params.get('limit', 100))
    qs = qs[:limit]

    data = []
    for order in qs:
        data.append({
            'id': order.id,
            'order_number': order.order_number,
            'customer_name': order.customer_name,
            'customer_phone': order.customer_phone,
            'customer_email': order.customer_email,
            'delivery_type': order.delivery_type,
            'delivery_type_display': order.get_delivery_type_display(),
            'address': order.address,
            'table_number': order.table_number,
            'payment_method': order.payment_method,
            'payment_status': order.payment_status,
            'subtotal': str(order.subtotal),
            'delivery_fee': str(order.delivery_fee),
            'total': str(order.total),
            'status': order.status,
            'status_display': order.get_status_display(),
            'notes': order.notes,
            'created_at': order.created_at,
            'updated_at': order.updated_at,
            'items': [{
                'name': item.menu_item.name,
                'quantity': item.quantity,
                'unit_price': str(item.unit_price),
                'subtotal': str(item.subtotal),
            } for item in order.items.all()],
        })
    return Response(data)


# ==========================================
# 5. MISE À JOUR STATUT (admin)
# ==========================================
@api_view(['POST'])
@permission_classes([IsAdminUser])
def update_order_status(request, order_id):
    order = get_object_or_404(RestaurantOrder, id=order_id)
    new_status = request.data.get('status')

    valid_statuses = [s[0] for s in RestaurantOrder.STATUS_CHOICES]
    if new_status not in valid_statuses:
        return Response(
            {'error': f'Statut invalide. Choix possibles : {", ".join(valid_statuses)}'},
            status=status.HTTP_400_BAD_REQUEST
        )

    order.status = new_status
    order.save()

    return Response({
        'status': 'ok',
        'order_number': order.order_number,
        'new_status': order.status,
        'new_status_display': order.get_status_display(),
    })


# ==========================================
# 6. STATISTIQUES RAPIDES (admin)
# ==========================================
@api_view(['GET'])
@permission_classes([IsAdminUser])
def restaurant_stats(request):
    total_orders = RestaurantOrder.objects.count()
    pending = RestaurantOrder.objects.filter(status='pending').count()
    preparing = RestaurantOrder.objects.filter(status='preparing').count()
    delivering = RestaurantOrder.objects.filter(status='delivering').count()
    delivered = RestaurantOrder.objects.filter(status='delivered').count()
    cancelled = RestaurantOrder.objects.filter(status='cancelled').count()

    revenue_total = RestaurantOrder.objects.exclude(
        status='cancelled'
    ).aggregate(total=Sum('total'))['total'] or 0

    today = timezone.now().date()
    revenue_today = RestaurantOrder.objects.filter(
        created_at__date=today
    ).exclude(status='cancelled').aggregate(total=Sum('total'))['total'] or 0

    return Response({
        'orders': {
            'total': total_orders,
            'pending': pending,
            'preparing': preparing,
            'delivering': delivering,
            'delivered': delivered,
            'cancelled': cancelled,
        },
        'revenue': {
            'total': str(revenue_total),
            'today': str(revenue_today),
        },
    })