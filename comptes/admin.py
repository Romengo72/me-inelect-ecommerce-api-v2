# comptes/admin.py
from django.contrib import admin
from .models import (
    Profile, SiteSettings, AdZone, PoleNews, SiteVisit, EmployeePermission, SubscriptionPlan, Revenue
)
from .models import ContactMessage
from .models import JobPosition


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ('id', 'ticker_enabled', 'ticker_speed', 'updated_at')


@admin.register(AdZone)
class AdZoneAdmin(admin.ModelAdmin):
    list_display = ('title', 'position', 'is_active', 'order', 'annonceur_name')
    list_filter = ('position', 'is_active')
    search_fields = ('title', 'annonceur_name')


@admin.register(PoleNews)
class PoleNewsAdmin(admin.ModelAdmin):
    list_display = ('title', 'pole', 'is_published', 'published_at')
    list_filter = ('pole', 'is_published')
    search_fields = ('title', 'content')


@admin.register(EmployeePermission)
class EmployeePermissionAdmin(admin.ModelAdmin):
    list_display = ('user', 'can_access_chat', 'can_manage_news', 'can_manage_ads')


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'name', 'email', 'is_read', 'created_at')
    list_filter = ('is_read', 'is_spam', 'created_at')
    search_fields = ('name', 'email', 'subject', 'message')
    readonly_fields = ('created_at', 'ip_address')


# ⭐ NOUVEAUX MODÈLES — Hiérarchie & Finances
@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price_monthly', 'price_yearly', 'is_active')
    list_editable = ('price_monthly', 'price_yearly', 'is_active')
    search_fields = ('name', 'description')


@admin.register(Revenue)
class RevenueAdmin(admin.ModelAdmin):
    list_display = ('source', 'amount', 'description', 'user', 'created_at')
    list_filter = ('source', 'created_at')
    search_fields = ('description', 'reference')
    readonly_fields = ('created_at',)    


@admin.register(JobPosition)
class JobPositionAdmin(admin.ModelAdmin):
    list_display = ('name', 'service', 'order', 'is_active',
                    'can_view_finances', 'can_manage_orders', 'can_manage_clients')
    list_filter = ('is_active', 'service')
    list_editable = ('order', 'is_active')
    search_fields = ('name', 'service', 'description')

# ... enregistrement Profile existant si ce n'est pas fait ...