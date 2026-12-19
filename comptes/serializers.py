# comptes/serializers.py
from rest_framework import serializers
from django.contrib.auth.models import User


class CustomUserDetailsSerializer(serializers.ModelSerializer):
    """Serializer enrichi — expose le rôle, la catégorie et les permissions du Profile"""
    role = serializers.SerializerMethodField()
    category = serializers.SerializerMethodField()
    can_access_genealogy = serializers.SerializerMethodField()
    can_access_shop_discount = serializers.SerializerMethodField()
    can_access_legend = serializers.SerializerMethodField()
    can_access_restaurant_discount = serializers.SerializerMethodField()
    restaurant_discount_percent = serializers.SerializerMethodField()
    shop_discount_percent = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'pk', 'username', 'email', 'first_name', 'last_name',
            'is_staff', 'is_superuser',
            'role', 'category',
            'can_access_genealogy', 'can_access_shop_discount',
            'can_access_legend', 'can_access_restaurant_discount',
            'restaurant_discount_percent', 'shop_discount_percent',
        )
        read_only_fields = ('email', 'is_staff', 'is_superuser')

    def _get_profile(self, obj):
        try:
            return obj.profile
        except Exception:
            return None

    def get_role(self, obj):
        # Un superuser est toujours "admin"
        if obj.is_superuser:
            return 'admin'
        profile = self._get_profile(obj)
        if profile:
            if profile.role == 'admin':
                return 'admin'
            if profile.role == 'gestionnaire' or (obj.is_staff and profile.role == 'client'):
                return 'gestionnaire'
            return profile.role
        return 'gestionnaire' if obj.is_staff else 'client'

    def get_category(self, obj):
        profile = self._get_profile(obj)
        return profile.category if profile else 'simple'

    def get_can_access_genealogy(self, obj):
        profile = self._get_profile(obj)
        return profile.can_access_genealogy if profile else False

    def get_can_access_shop_discount(self, obj):
        profile = self._get_profile(obj)
        return profile.can_access_shop_discount if profile else False

    def get_can_access_legend(self, obj):
        profile = self._get_profile(obj)
        return profile.can_access_legend if profile else False

    def get_can_access_restaurant_discount(self, obj):
        profile = self._get_profile(obj)
        return profile.can_access_restaurant_discount if profile else False

    def get_restaurant_discount_percent(self, obj):
        profile = self._get_profile(obj)
        return profile.restaurant_discount_percent if profile else 0

    def get_shop_discount_percent(self, obj):
        profile = self._get_profile(obj)
        return profile.shop_discount_percent if profile else 0