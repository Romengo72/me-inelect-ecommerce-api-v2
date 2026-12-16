# comptes/serializers.py
from rest_framework import serializers
from django.contrib.auth.models import User

class CustomUserDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('pk', 'username', 'email', 'first_name', 'last_name', 'is_staff', 'is_superuser')
        read_only_fields = ('email', 'is_staff', 'is_superuser')