# genealogy/admin.py
from django.contrib import admin
from .models import FamilyMember


@admin.register(FamilyMember)
class FamilyMemberAdmin(admin.ModelAdmin):
    list_display = (
        'first_name', 'last_name', 'gender', 'generation',
        'is_living', 'biometric_enrolled', 'owner', 'created_at',
    )
    list_filter = ('gender', 'is_living', 'biometric_enrolled', 'generation')
    search_fields = ('first_name', 'last_name', 'owner__username', 'owner__email')
    readonly_fields = ('created_at', 'updated_at', 'generation')
    filter_horizontal = ('parents', 'spouses')