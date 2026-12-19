# restaurant/admin.py
from django.contrib import admin
from .models import MenuCategory, MenuItem, RestaurantOrder, RestaurantOrderItem


@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'order', 'is_active')
    list_editable = ('order', 'is_active')


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'category', 'price',
        'price_premium', 'price_vip', 'price_legendaire',
        'is_available', 'is_featured', 'order'
    )
    list_filter = ('category', 'is_available', 'is_featured')
    list_editable = (
        'price',
        'price_premium', 'price_vip', 'price_legendaire',
        'is_available', 'is_featured', 'order'
    )
    search_fields = ('name', 'description')


class RestaurantOrderItemInline(admin.TabularInline):
    model = RestaurantOrderItem
    extra = 0
    readonly_fields = ('menu_item', 'quantity', 'unit_price', 'subtotal')


@admin.register(RestaurantOrder)
class RestaurantOrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'customer_name', 'customer_phone', 'total', 'status', 'created_at')
    list_filter = ('status', 'delivery_type', 'payment_method', 'created_at')
    search_fields = ('order_number', 'customer_name', 'customer_phone')
    inlines = [RestaurantOrderItemInline]
    readonly_fields = ('order_number', 'subtotal', 'delivery_fee', 'total', 'created_at', 'updated_at')