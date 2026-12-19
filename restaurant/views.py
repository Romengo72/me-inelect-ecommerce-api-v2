# restaurant/views.py
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import MenuCategory, MenuItem, RestaurantOrder, RestaurantOrderItem
import random
import string


@api_view(['GET'])
@permission_classes([AllowAny])
def get_menu(request):
    """Retourne le menu complet (catégories + plats)"""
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
                'price': str(item.price),
                'image': request.build_absolute_uri(item.image.url) if item.image else None,
                'is_featured': item.is_featured,
                'preparation_time': item.preparation_time,
            } for item in items]
        })
    return Response(data)


@api_view(['POST'])
@permission_classes([AllowAny])
def create_order(request):
    """Crée une commande"""
    data = request.data
    items = data.get('items', [])

    if not items:
        return Response({'error': 'Panier vide'}, status=400)

    name = (data.get('customer_name') or '').strip()
    phone = (data.get('customer_phone') or '').strip()
    if not name or not phone:
        return Response({'error': 'Nom et téléphone obligatoires'}, status=400)

    delivery_type = data.get('delivery_type', 'delivery')
    if delivery_type == 'delivery' and not (data.get('address') or '').strip():
        return Response({'error': 'Adresse obligatoire pour la livraison'}, status=400)

    # Génère un numéro de commande unique
    order_number = 'R' + ''.join(random.choices(string.digits, k=6))
    while RestaurantOrder.objects.filter(order_number=order_number).exists():
        order_number = 'R' + ''.join(random.choices(string.digits, k=6))

    # Calcule les totaux
    subtotal = 0
    order_items_data = []
    for item_data in items:
        try:
            menu_item = MenuItem.objects.get(id=item_data['menu_item_id'], is_available=True)
        except MenuItem.DoesNotExist:
            return Response(
                {'error': f'Plat introuvable: {item_data["menu_item_id"]}'},
                status=400
            )
        qty = max(1, int(item_data.get('quantity', 1)))
        item_subtotal = menu_item.price * qty
        subtotal += item_subtotal
        order_items_data.append({
            'menu_item': menu_item,
            'quantity': qty,
            'unit_price': menu_item.price,
            'subtotal': item_subtotal,
        })

    delivery_fee = 1000 if delivery_type == 'delivery' else 0
    total = subtotal + delivery_fee

    order = RestaurantOrder.objects.create(
        order_number=order_number,
        customer_name=name,
        customer_phone=phone,
        customer_email=data.get('customer_email', ''),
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

    return Response({
        'status': 'ok',
        'order_number': order.order_number,
        'order_id': order.id,
        'total': str(order.total),
        'message': f'Commande #{order.order_number} créée avec succès !',
    }, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_order_status(request, order_number):
    """Vérifier le statut d'une commande (public)"""
    order = get_object_or_404(RestaurantOrder, order_number=order_number)
    return Response({
        'order_number': order.order_number,
        'status': order.status,
        'status_display': order.get_status_display(),
        'total': str(order.total),
        'created_at': order.created_at,
        'customer_name': order.customer_name,
    })


@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_orders(request):
    """Liste toutes les commandes (admin)"""
    qs = RestaurantOrder.objects.all().prefetch_related('items__menu_item')
    status_filter = request.query_params.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)

    data = []
    for order in qs[:100]:
        data.append({
            'id': order.id,
            'order_number': order.order_number,
            'customer_name': order.customer_name,
            'customer_phone': order.customer_phone,
            'delivery_type': order.delivery_type,
            'delivery_type_display': order.get_delivery_type_display(),
            'payment_method': order.payment_method,
            'total': str(order.total),
            'status': order.status,
            'status_display': order.get_status_display(),
            'created_at': order.created_at,
            'items': [{
                'name': item.menu_item.name,
                'quantity': item.quantity,
                'unit_price': str(item.unit_price),
                'subtotal': str(item.subtotal),
            } for item in order.items.all()],
        })
    return Response(data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def update_order_status(request, order_id):
    """Met à jour le statut d'une commande"""
    order = get_object_or_404(RestaurantOrder, id=order_id)
    new_status = request.data.get('status')
    valid = [s[0] for s in RestaurantOrder.STATUS_CHOICES]
    if new_status not in valid:
        return Response({'error': 'Statut invalide'}, status=400)
    order.status = new_status
    order.save()
    return Response({'status': 'ok', 'order_status': order.status})