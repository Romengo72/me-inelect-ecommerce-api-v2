# comptes/admin.py
from django.contrib import admin
from .models import (
    Profile, SiteSettings, AdZone, PoleNews, SiteVisit, EmployeePermission
)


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


# ... enregistrement Profile existant si ce n'est pas fait ...