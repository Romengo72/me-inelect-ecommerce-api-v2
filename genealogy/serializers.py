# genealogy/serializers.py
from rest_framework import serializers
from django.conf import settings
from .models import (
    FamilyMember, Family, FamilyMembership, FamilyInvite,
    recalculate_generations, get_or_create_personal_family,
)


class FamilyMembershipSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = FamilyMembership
        fields = ('id', 'user_id', 'username', 'email', 'full_name', 'role', 'joined_at')
        read_only_fields = fields

    def get_full_name(self, obj):
        return obj.user.get_full_name() or obj.user.username


class FamilySerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()
    my_role = serializers.SerializerMethodField()
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = Family
        fields = (
            'id', 'name', 'slug', 'description',
            'created_by_username', 'created_at', 'updated_at',
            'member_count', 'my_role',
            # ⭐ Phase 5.3 — visibilité publique
            'is_public', 'public_alias', 'allow_contact',
        )
        read_only_fields = (
            'id', 'slug', 'created_by_username', 'created_at', 'updated_at',
            'member_count', 'my_role',
        )

    def get_member_count(self, obj):
        return obj.family_members.count()

    def get_my_role(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return None
        m = obj.memberships.filter(user=request.user).first()
        return m.role if m else None


class FamilyInviteSerializer(serializers.ModelSerializer):
    class Meta:
        model = FamilyInvite
        fields = ('id', 'email', 'role', 'token', 'created_at', 'accepted')
        read_only_fields = ('id', 'token', 'created_at', 'accepted')


class FamilyMemberSerializer(serializers.ModelSerializer):
    parent_ids = serializers.PrimaryKeyRelatedField(
        source='parents',
        queryset=FamilyMember.objects.all(),
        many=True,
        required=False,
    )
    spouse_ids = serializers.PrimaryKeyRelatedField(
        source='spouses',
        queryset=FamilyMember.objects.all(),
        many=True,
        required=False,
    )
    children_ids = serializers.SerializerMethodField(read_only=True)
    photo = serializers.SerializerMethodField(read_only=True)
    family_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = FamilyMember
        fields = (
            'id', 'family_id',
            'first_name', 'last_name', 'maiden_name', 'gender',
            'birth_date', 'death_date', 'birth_place', 'death_place',
            'photo', 'biography', 'is_living',
            'generation',
            'parent_ids', 'spouse_ids', 'children_ids',
            'biometric_enrolled',
            'created_at', 'updated_at',
        )
        read_only_fields = (
            'id', 'family_id', 'generation', 'children_ids',
            'biometric_enrolled', 'photo', 'created_at', 'updated_at',
        )

    def get_children_ids(self, obj):
        return list(obj.children.values_list('id', flat=True))

    def get_photo(self, obj):
        if not obj.photo:
            return None
        s = str(obj.photo)
        if s.startswith('http://') or s.startswith('https://'):
            return s
        request = self.context.get('request')
        if request:
            return request.build_absolute_uri(
                settings.MEDIA_URL.rstrip('/') + '/' + s.lstrip('/')
            )
        return s

    def validate(self, data):
        """
        ⭐ v3 : validation family-based (partage familial autorisé).
        Un user peut lier des membres si les deux appartiennent à une famille commune.
        """
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return data

        # Familles accessibles à l'user
        user_family_ids = set(
            FamilyMembership.objects.filter(
                user=request.user,
            ).values_list('family_id', flat=True)
        )
        # Fallback legacy : membres dont l'user est owner
        owner_family_ids = set(
            FamilyMember.objects.filter(
                owner=request.user, family__isnull=False,
            ).values_list('family_id', flat=True)
        )
        accessible_family_ids = user_family_ids | owner_family_ids

        for field_name in ('parents', 'spouses'):
            related = data.get(field_name, [])
            for member in related:
                # Le membre lié doit être dans une famille accessible
                if member.family_id and member.family_id not in accessible_family_ids:
                    raise serializers.ValidationError({
                        field_name: (
                            "Ce membre n'appartient pas à une de vos familles."
                        )
                    })
                # Interdit de se lier soi-même
                if self.instance and member.id == self.instance.id:
                    raise serializers.ValidationError({
                        field_name: (
                            "Un membre ne peut pas être son propre parent ou conjoint."
                        )
                    })
        return data

    def create(self, validated_data):
        parents = validated_data.pop('parents', [])
        spouses = validated_data.pop('spouses', [])
        family = self.context.get('family')
        request = self.context.get('request')
        if not family and request and request.user.is_authenticated:
            family = get_or_create_personal_family(request.user)
        if family:
            validated_data['family'] = family
        member = FamilyMember.objects.create(**validated_data)
        if parents:
            member.parents.set(parents)
        if spouses:
            member.spouses.set(spouses)
        if member.family:
            recalculate_generations(member.family)
        member.refresh_from_db()
        return member

    def update(self, instance, validated_data):
        parents = validated_data.pop('parents', None)
        spouses = validated_data.pop('spouses', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if parents is not None:
            instance.parents.set(parents)
        if spouses is not None:
            instance.spouses.set(spouses)
        # ⭐ v3 : recalculate_generations utilise FAMILY (pas owner)
        if instance.family:
            recalculate_generations(instance.family)
        instance.refresh_from_db()
        return instance