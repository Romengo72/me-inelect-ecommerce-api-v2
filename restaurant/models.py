# restaurant/models.py
from django.db import models


class MenuCategory(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=10, blank=True, help_text="Emoji ex: 🍔")
    order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['order', 'name']
        verbose_name = "Catégorie de menu"
        verbose_name_plural = "Catégories de menu"

    def __str__(self):
        return self.name


class MenuItem(models.Model):
    category = models.ForeignKey(MenuCategory, on_delete=models.CASCADE, related_name='items')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)  # prix Simple

    # ⭐ PRIX DIFFÉRENCIÉS PAR CATÉGORIE
    price_premium = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    price_vip = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    price_legendaire = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )

    image = models.ImageField(upload_to='restaurant/menu/', blank=True, null=True)
    is_available = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    order = models.IntegerField(default=0)
    preparation_time = models.CharField(max_length=50, blank=True, help_text="Ex: 15 min")

    class Meta:
        ordering = ['order', 'name']
        verbose_name = "Plat"
        verbose_name_plural = "Plats"

    def get_price_for_category(self, category):
        mapping = {
            'premium': self.price_premium,
            'vip': self.price_vip,
            'legendaire': self.price_legendaire,
        }
        price = mapping.get(category)
        return price if price is not None else self.price

    def __str__(self):
        return f"{self.name} — {self.price} XAF"


class RestaurantOrder(models.Model):
    DELIVERY_TYPES = [
        ('delivery', 'Livraison à domicile'),
        ('pickup', 'À emporter'),
        ('dine_in', 'Sur place'),
    ]
    PAYMENT_METHODS = [
        ('cash', 'Espèces à la livraison'),
        ('cash_on_pickup', 'Espèces au retrait'),
        ('mobile_money', 'Mobile Money'),
    ]
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('confirmed', 'Confirmée'),
        ('preparing', 'En préparation'),
        ('ready', 'Prête'),
        ('delivering', 'En livraison'),
        ('delivered', 'Livrée'),
        ('cancelled', 'Annulée'),
    ]

    order_number = models.CharField(max_length=20, unique=True)
    customer_name = models.CharField(max_length=200)
    customer_phone = models.CharField(max_length=30)
    customer_email = models.EmailField(blank=True)

    delivery_type = models.CharField(max_length=20, choices=DELIVERY_TYPES, default='delivery')
    address = models.TextField(blank=True)
    table_number = models.CharField(max_length=10, blank=True)

    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='cash')
    payment_status = models.CharField(max_length=20, default='pending', choices=[
        ('pending', 'En attente'),
        ('paid', 'Payé'),
        ('failed', 'Échoué'),
    ])

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Commande restaurant"
        verbose_name_plural = "Commandes restaurant"

    def __str__(self):
        return f"Commande #{self.order_number} — {self.customer_name}"


class RestaurantOrderItem(models.Model):
    order = models.ForeignKey(RestaurantOrder, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.quantity}× {self.menu_item.name}"