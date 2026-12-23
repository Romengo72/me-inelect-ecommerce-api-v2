# comptes/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


# ==========================================
# 0. JOBPOSITION — Postes de la structure
# ==========================================
class JobPosition(models.Model):
    """Poste / fonction dans la structure ME INELECT (template de permissions)"""
    name = models.CharField(max_length=100, unique=True)
    service = models.CharField(max_length=100, blank=True, help_text="Pôle ou service")
    description = models.TextField(blank=True)

    can_view_finances = models.BooleanField(default=False)
    can_manage_orders = models.BooleanField(default=False)
    can_manage_clients = models.BooleanField(default=False)
    can_manage_messages = models.BooleanField(default=False)
    can_manage_news = models.BooleanField(default=False)
    can_manage_ads = models.BooleanField(default=False)
    can_manage_ticker = models.BooleanField(default=False)
    can_manage_employees = models.BooleanField(default=False)
    can_access_chat = models.BooleanField(default=True)
    can_view_visitors = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)
    order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', 'name']
        verbose_name = "Poste"
        verbose_name_plural = "Postes"

    def __str__(self):
        return self.name + (f" ({self.service})" if self.service else "")


# ==========================================
# 1. PROFILE — Profil utilisateur étendu
# ==========================================
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    adresse = models.CharField(max_length=255, blank=True)
    ville = models.CharField(max_length=100, blank=True)
    code_postal = models.CharField(max_length=20, blank=True)
    telephone = models.CharField(max_length=30, blank=True)

    is_genealogy_subscriber = models.BooleanField(default=False)
    genealogy_payment_date = models.DateTimeField(null=True, blank=True)

    CATEGORY_CHOICES = [
        ('simple', 'Simple'),
        ('premium', 'Premium'),
        ('vip', 'VIP'),
        ('legendaire', 'Légendaire'),
    ]
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='simple')

    can_access_genealogy = models.BooleanField(default=False)
    can_access_shop_discount = models.BooleanField(default=False)
    can_access_legend = models.BooleanField(default=False)
    can_access_restaurant_discount = models.BooleanField(default=False)

    restaurant_discount_percent = models.IntegerField(
        default=0, help_text="Remise restaurant en %"
    )
    shop_discount_percent = models.IntegerField(
        default=0, help_text="Remise Me_Shop en %"
    )

    ROLE_CHOICES = [
        ('client', 'Client'),
        ('agent', 'Agent (sans responsabilité)'),
        ('gestionnaire', 'Gestionnaire'),
        ('admin', 'Administrateur'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='client')

    is_employee = models.BooleanField(
        default=False,
        help_text="True = employé de la structure (créé par admin), False = client"
    )

    position = models.ForeignKey(
        JobPosition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='employees',
        help_text="Poste occupé (pour les employés uniquement)"
    )

    def __str__(self):
        return f"Profil de {self.user.username}"


# ==========================================
# 2. SITE SETTINGS
# ==========================================
class SiteSettings(models.Model):
    id = models.BigAutoField(primary_key=True)
    ticker_enabled = models.BooleanField(default=True)
    ticker_text = models.TextField(
        default="Bienvenue chez ME INELECT — Votre partenaire, nos solutions !"
    )
    ticker_speed = models.IntegerField(default=25, help_text="Durée d'un cycle en secondes")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Paramètres du site"
        verbose_name_plural = "Paramètres du site"

    def __str__(self):
        return "Paramètres du site"


# ==========================================
# 3. ADZONE
# ==========================================
class AdZone(models.Model):
    POSITIONS = [
        ('hero', 'Sous le Hero'),
        ('middle', 'Section centrale'),
        ('bottom', 'Section basse'),
    ]

    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=300, blank=True)
    link_url = models.URLField(blank=True, null=True)
    image = models.ImageField(upload_to='ads/', blank=True, null=True)
    background_color = models.CharField(max_length=7, default='#e11d48')
    text_color = models.CharField(max_length=7, default='#ffffff')
    position = models.CharField(max_length=20, choices=POSITIONS, default='middle')
    is_active = models.BooleanField(default=True)
    order = models.IntegerField(default=0)
    annonceur_name = models.CharField(max_length=200, blank=True)
    annonceur_contact = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', '-created_at']
        verbose_name = "Zone publicitaire"
        verbose_name_plural = "Zones publicitaires"

    def __str__(self):
        return f"{self.title} ({self.get_position_display()})"


# ==========================================
# 4. POLENEWS
# ==========================================
class PoleNews(models.Model):
    POLES = [
        ('commerce', 'Commerce Général'),
        ('informatique', 'Électronique & Informatique'),
        ('import_export', 'Import & Export'),
        ('voyage', 'Procédure de Voyage'),
        ('langues', 'Cours de Langues'),
        ('restauration', 'Restauration'),
        ('russie', 'Succursale Russie'),
    ]

    pole = models.CharField(max_length=50, choices=POLES)
    title = models.CharField(max_length=200)
    content = models.TextField()
    image = models.ImageField(upload_to='news/', blank=True, null=True)
    is_published = models.BooleanField(default=True)
    published_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-published_at']
        verbose_name = "Actualité de pôle"
        verbose_name_plural = "Actualités des pôles"

    def __str__(self):
        return f"[{self.get_pole_display()}] {self.title}"


# ==========================================
# 5. SITEVISIT
# ==========================================
class SiteVisit(models.Model):
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    path = models.CharField(max_length=500, blank=True)
    visited_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-visited_at']
        verbose_name = "Visite"
        verbose_name_plural = "Visites"

    def __str__(self):
        return f"{self.ip_address} → {self.path}"


# ==========================================
# 6. EMPLOYEEPERMISSION
# ==========================================
class EmployeePermission(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='employee_permissions'
    )

    can_view_finances = models.BooleanField(default=True)
    can_manage_orders = models.BooleanField(default=True)
    can_manage_clients = models.BooleanField(default=True)
    can_manage_messages = models.BooleanField(default=True)

    can_manage_news = models.BooleanField(default=False)
    can_manage_ads = models.BooleanField(default=False)
    can_manage_ticker = models.BooleanField(default=False)

    can_manage_employees = models.BooleanField(default=False)
    can_access_chat = models.BooleanField(default=True)
    can_view_visitors = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Permission employé"
        verbose_name_plural = "Permissions employés"

    def __str__(self):
        return f"Permissions de {self.user.username}"


# ==========================================
# 7. CONTACTMESSAGE
# ==========================================
class ContactMessage(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    is_spam = models.BooleanField(default=False)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Message de contact"
        verbose_name_plural = "Messages de contact"

    def __str__(self):
        return f"[{self.subject}] {self.name} <{self.email}>"


# ==========================================
# 8. SUBSCRIPTIONPLAN
# ==========================================
class SubscriptionPlan(models.Model):
    CATEGORY_CHOICES = [
        ('simple', 'Simple (Gratuit)'),
        ('premium', 'Premium'),
        ('vip', 'VIP'),
        ('legendaire', 'Légendaire'),
    ]

    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price_monthly = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    price_yearly = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    features = models.TextField(blank=True, help_text="Une ligne = un avantage")
    is_active = models.BooleanField(default=True)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order']
        verbose_name = "Plan d'abonnement"
        verbose_name_plural = "Plans d'abonnement"

    def __str__(self):
        return self.name


# ==========================================
# 9. REVENUE
# ==========================================
class Revenue(models.Model):
    SOURCES = [
        ('genealogy', 'Généalogie'),
        ('shop', 'Me_Shop'),
        ('legend', 'Me2/3Legend'),
        ('restaurant', 'Me_Restaurant'),
        ('ads', 'Me_Ads / Publicités'),
        ('subscription', 'Abonnements'),
        ('other', 'Autre'),
    ]
    source = models.CharField(max_length=20, choices=SOURCES)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=300)
    reference = models.CharField(max_length=100, blank=True)
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='revenues'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Revenu"
        verbose_name_plural = "Revenus"

    def __str__(self):
        return f"[{self.get_source_display()}] {self.amount} XAF — {self.description[:50]}"

class AuditLog(models.Model):
    """Journal des actions sensibles (audit trail)."""
    ACTIONS = [
        ('role_change', 'Changement de rôle'),
        ('category_change', 'Changement de catégorie'),
        ('permission_change', 'Changement de permission'),
        ('employee_create', 'Création employé'),
        ('employee_delete', 'Désactivation employé'),
        ('client_update', 'Mise à jour client'),
    ]

    actor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True,
        related_name='audit_logs', help_text="Qui a fait l'action"
    )
    target = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True,
        related_name='audit_targets', help_text="Sur qui"
    )
    action = models.CharField(max_length=50, choices=ACTIONS)
    field = models.CharField(max_length=100, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    extra = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['action', '-created_at']),
            models.Index(fields=['target', '-created_at']),
        ]

    def __str__(self):
        return f"{self.action} par {self.actor} sur {self.target} @ {self.created_at}"        