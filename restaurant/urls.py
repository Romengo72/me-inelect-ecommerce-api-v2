# restaurant/urls.py
from django.urls import path
from . import views

app_name = 'restaurant'

urlpatterns = [
    path('menu/', views.get_menu, name='menu'),
    path('orders/', views.create_order, name='create_order'),
    path('orders/list/', views.list_orders, name='list_orders'),
    path('orders/<str:order_number>/', views.get_order_status, name='order_status'),
    path('orders/<int:order_id>/status/', views.update_order_status, name='update_order_status'),
    path('stats/', views.restaurant_stats, name='restaurant_stats'),
]