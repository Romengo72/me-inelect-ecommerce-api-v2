# comptes/serializers.py
from rest_framework import serializers
from django.contrib.auth.models import User


class CustomUserDetailsSerializer(serializers.ModelSerializer):
    """Serializer enrichi — expose le rôle, la catégorie, is_employee et permissions"""
    is_employee = serializers.SerializerMethodField()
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
            'is_employee', 'role', 'category',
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

    def get_is_employee(self, obj):
        profile = self._get_profile(obj)
        return profile.is_employee if profile else False

    def get_role(self, obj):
        if obj.is_superuser:
            return 'admin'
        if obj.is_staff:
            return 'gestionnaire'
        profile = self._get_profile(obj)
        if profile and profile.is_employee:
            return 'agent'
        return 'client'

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