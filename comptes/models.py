from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

class Profile(models.Model):
    """Modèle pour les informations supplémentaires du client"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    adresse = models.TextField(blank=True, verbose_name="Adresse")
    ville = models.CharField(max_length=100, blank=True, verbose_name="Ville")
    code_postal = models.CharField(max_length=10, blank=True, verbose_name="Code postal")
    telephone = models.CharField(max_length=15, blank=True, verbose_name="Téléphone")
    is_genealogy_subscriber = models.BooleanField(default=False)
    genealogy_payment_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Profil"
        verbose_name_plural = "Profils"

    # ⭐ HIÉRARCHIE CLIENTS (nouvelle architecture)
    CATEGORY_CHOICES = [
        ('simple', 'Simple'),
        ('premium', 'Premium'),
        ('vip', 'VIP'),
        ('legendaire', 'Légendaire'),
    ]
    category = models.CharField(
        max_length=20, choices=CATEGORY_CHOICES, default='simple'
    )

    # ⭐ DROITS ACCORDÉS PAR L'ADMIN selon la catégorie
    can_access_genealogy = models.BooleanField(default=False)
    can_access_shop_discount = models.BooleanField(default=False)
    can_access_legend = models.BooleanField(default=False)
    can_access_restaurant_discount = models.BooleanField(default=False)

    # ⭐ REMISES PERSONNALISÉES (%)
    restaurant_discount_percent = models.IntegerField(
        default=0, help_text="Remise restaurant en %"
    )
    shop_discount_percent = models.IntegerField(
        default=0, help_text="Remise Me_Shop en %"
    )

    # ⭐ RÔLE MÉTIER (distinct du is_staff Django)
    ROLE_CHOICES = [
        ('client', 'Client'),
        ('gestionnaire', 'Gestionnaire'),
        ('admin', 'Administrateur'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='client')        

    def __str__(self):
        return f"Profil de {self.user.username}"

# Signal pour créer automatiquement un profil lors de la création d'un utilisateur
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    instance.profile.save()
    
# Create your models here.

# ==========================================
# ⭐ NOUVEAUX MODÈLES — Portail ME INELECT
# ==========================================

class SiteSettings(models.Model):
    """Configuration globale du site (gérée par l'admin)"""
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


class AdZone(models.Model):
    """Zones publicitaires administrables"""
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


class PoleNews(models.Model):
    """Actualités par pôle d'activité (admin-managed)"""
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


class SiteVisit(models.Model):
    """Enregistrement des visites pour compteur"""
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    path = models.CharField(max_length=500, blank=True)
    visited_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-visited_at']
        verbose_name = "Visite"
        verbose_name_plural = "Visites"


class EmployeePermission(models.Model):
    """Permissions granulaires pour les gestionnaires et employés"""
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='employee_permissions'
    )

    # ⭐ Gestion commerciale et financière
    can_view_finances = models.BooleanField(default=True)
    can_manage_orders = models.BooleanField(default=True)
    can_manage_clients = models.BooleanField(default=True)
    can_manage_messages = models.BooleanField(default=True)

    # ⭐ Gestion contenu
    can_manage_news = models.BooleanField(default=False)
    can_manage_ads = models.BooleanField(default=False)
    can_manage_ticker = models.BooleanField(default=False)

    # ⭐ Gestion équipe
    can_manage_employees = models.BooleanField(default=False)
    can_access_chat = models.BooleanField(default=True)
    can_view_visitors = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Permissions de {self.user.username}"        


# ==========================================
# ⭐ NOUVEAUX MODÈLES — Hiérarchie & Finances
# ==========================================

class SubscriptionPlan(models.Model):
    """Offres d'abonnement par catégorie (admin-managed)"""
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


class Revenue(models.Model):
    """Journal des revenus pour le tableau de bord financier"""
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

class ContactMessage(models.Model):
    """Messages du formulaire de contact"""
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