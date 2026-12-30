# genealogy/views.py
import json
from django.db import transaction
import requests

from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone

from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser

from .models import (
    FamilyMember, Family, FamilyMembership, FamilyInvite,
    recalculate_generations, get_or_create_personal_family,
)
from .serializers import (
    FamilyMemberSerializer,
    FamilySerializer,
    FamilyMembershipSerializer,
    FamilyInviteSerializer,
)
from .services import find_relationship, search_family
from .search_identity import search_identity
from difflib import SequenceMatcher


# ════════════════════════════════════════════════════════════════
# HELPERS
# ════════════════════════════════════════════════════════════════

def user_has_genealogy_access(user):
    if user.is_superuser:
        return True
    try:
        profile = user.profile
    except Exception:
        return False
    return bool(profile.is_genealogy_subscriber or profile.can_access_genealogy)


def user_has_paid_genealogy(user):
    try:
        profile = user.profile
    except Exception:
        return False
    return bool(profile.is_genealogy_subscriber)


def _get_family_access(user, family_id, min_role='viewer'):
    try:
        membership = FamilyMembership.objects.select_related('family').get(
            family_id=family_id, user=user,
        )
    except FamilyMembership.DoesNotExist:
        return None, None
    order = {'viewer': 0, 'editor': 1, 'owner': 2}
    if order.get(membership.role, 0) < order.get(min_role, 0):
        return None, None
    return membership.family, membership


# ════════════════════════════════════════════════════════════════
# v1 — LEGACY ENDPOINTS
# ════════════════════════════════════════════════════════════════

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def genealogy_access(request):
    profile = getattr(request.user, 'profile', None)
    return Response({
        'has_access': user_has_genealogy_access(request.user),
        'paid': user_has_paid_genealogy(request.user),
        'payment_date': getattr(profile, 'genealogy_payment_date', None) if profile else None,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def genealogy_tree(request):
    if not user_has_genealogy_access(request.user):
        return Response(
            {'error': "Accès refusé. Payez 100 FCFA pour accéder à la généalogie."},
            status=status.HTTP_403_FORBIDDEN,
        )
    members = list(
        FamilyMember.objects.filter(owner=request.user)
        .prefetch_related('parents', 'spouses', 'children')
    )
    serializer = FamilyMemberSerializer(members, many=True, context={'request': request})
    roots = [m for m in members if not m.parents.exists()]
    if roots:
        roots.sort(key=lambda m: m.children.count(), reverse=True)
        root_id = roots[0].id
    elif members:
        root_id = members[0].id
    else:
        root_id = None
    return Response({'members': serializer.data, 'root_id': root_id})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def genealogy_stats(request):
    if not user_has_genealogy_access(request.user):
        return Response({'error': "Accès refusé."}, status=status.HTTP_403_FORBIDDEN)
    qs = FamilyMember.objects.filter(owner=request.user)
    total = qs.count()
    generations = qs.values('generation').distinct().count() if total else 0
    return Response({
        'total_members': total,
        'generations': generations,
        'living_members': qs.filter(is_living=True).count(),
        'males': qs.filter(gender='M').count(),
        'females': qs.filter(gender='F').count(),
        'photos_count': qs.exclude(photo='').exclude(photo__isnull=True).count(),
    })


# ════════════════════════════════════════════════════════════════
# v2 — FAMILY MEMBER VIEWSET
# ════════════════════════════════════════════════════════════════

class FamilyMemberViewSet(viewsets.ModelViewSet):
    """
    CRUD complet + actions photo et biométrie.
    ⭐ v2 FIX : get_queryset est family-based (pas owner-based) pour
    supporter le partage familial entre plusieurs users.
    """
    serializer_class = FamilyMemberSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.action == 'create':
            family_id = self.request.data.get('family_id')
            if family_id:
                try:
                    family = Family.objects.get(
                        id=family_id,
                        memberships__user=self.request.user,
                    )
                    context['family'] = family
                except (Family.DoesNotExist, ValueError, TypeError):
                    pass
        return context    

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not user_has_genealogy_access(request.user):
            raise PermissionDenied(
                "Accès refusé. Payez 100 FCFA pour accéder à la généalogie."
            )

    def get_queryset(self):
        # ⭐ FIX : tous les membres des familles dont l'user est membre
        # + fallback : membres dont l'user est owner (cas legacy)
        family_ids = FamilyMembership.objects.filter(
            user=self.request.user
        ).values_list('family_id', flat=True)
        return FamilyMember.objects.filter(
            Q(family_id__in=family_ids) | Q(owner=self.request.user)
        ).distinct()

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def perform_destroy(self, instance):
        family = instance.family
        instance.delete()
        if family:
            recalculate_generations(family)

    @action(detail=True, methods=['post'], url_path='photo',
            parser_classes=[MultiPartParser, FormParser])
    def upload_photo(self, request, pk=None):
        import cloudinary.uploader
        member = self.get_object()
        file = request.FILES.get('photo')
        if not file:
            return Response(
                {'error': "Aucune photo. Envoyez 'photo' en multipart/form-data."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if file.size > 5 * 1024 * 1024:
            return Response(
                {'error': "La photo dépasse 5 MB."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            result = cloudinary.uploader.upload(
                file,
                folder='me-inelect/genealogy/photos',
                transformation=[
                    {'width': 400, 'height': 400, 'crop': 'fill', 'gravity': 'face'},
                ],
                quality='auto',
            )
        except Exception as exc:
            return Response(
                {'error': f"Upload Cloudinary échoué : {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        member.photo = result['secure_url']
        member.save(update_fields=['photo'])
        return Response(
            FamilyMemberSerializer(member, context={'request': request}).data
        )

    @action(detail=True, methods=['post'], url_path='biometric/enroll',
            parser_classes=[MultiPartParser, FormParser])
    def enroll_biometric(self, request, pk=None):
        member = self.get_object()
        face_file = request.FILES.get('face')
        if not face_file:
            return Response(
                {'error': "Aucune image. Envoyez 'face' en multipart/form-data."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            import face_recognition
        except ImportError:
            return Response(
                {'error': "Reconnaissance faciale non installée sur le serveur."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        try:
            img = face_recognition.load_image_file(face_file)
            encodings = face_recognition.face_encodings(img)
        except Exception as exc:
            return Response(
                {'error': f"Erreur d'analyse de l'image : {exc}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not encodings:
            return Response(
                {'error': "Aucun visage détecté. Cadrez le visage, éclairez correctement."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        encryption_key = getattr(settings, 'BIOMETRIC_ENCRYPTION_KEY', '')
        if not encryption_key:
            return Response(
                {'error': "BIOMETRIC_ENCRYPTION_KEY non configurée côté serveur."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        try:
            from cryptography.fernet import Fernet
            fernet = Fernet(encryption_key.encode())
            encrypted = fernet.encrypt(json.dumps(encodings[0].tolist()).encode()).decode()
        except Exception as exc:
            return Response(
                {'error': f"Erreur de chiffrement : {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        member.biometric_embedding = encrypted
        member.biometric_enrolled = True
        member.save(update_fields=['biometric_embedding', 'biometric_enrolled'])
        return Response(
            FamilyMemberSerializer(member, context={'request': request}).data
        )


# ════════════════════════════════════════════════════════════════
# v2 — FAMILY ENDPOINTS
# ════════════════════════════════════════════════════════════════

@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def families_list_create(request):
    if request.method == 'GET':
        memberships = FamilyMembership.objects.filter(
            user=request.user
        ).select_related('family')
        families = [m.family for m in memberships]
        serializer = FamilySerializer(families, many=True, context={'request': request})
        return Response(serializer.data)

    name = (request.data.get('name') or '').strip()
    if not name:
        return Response({'error': "Le nom est requis."}, status=400)
    family = Family.objects.create(
        name=name,
        description=request.data.get('description', ''),
        created_by=request.user,
    )
    FamilyMembership.objects.create(family=family, user=request.user, role='owner')
    return Response(
        FamilySerializer(family, context={'request': request}).data,
        status=201,
    )


@api_view(['GET', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def family_detail(request, family_id):
    family, membership = _get_family_access(request.user, family_id, 'viewer')
    if not family:
        return Response({'error': "Accès refusé."}, status=403)
    if request.method == 'GET':
        return Response(FamilySerializer(family, context={'request': request}).data)
    if request.method == 'PATCH':
        if membership.role not in ('owner', 'editor'):
            return Response({'error': "Permissions insuffisantes."}, status=403)
        if 'name' in request.data:
            family.name = request.data['name']
        if 'description' in request.data:
            family.description = request.data['description']
        family.save()
        return Response(FamilySerializer(family, context={'request': request}).data)
    if membership.role != 'owner':
        return Response({'error': "Seul le propriétaire peut supprimer."}, status=403)
    family.delete()
    return Response({'status': 'ok'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def family_users_list(request, family_id):
    family, _ = _get_family_access(request.user, family_id, 'viewer')
    if not family:
        return Response({'error': "Accès refusé."}, status=403)
    ms = family.memberships.select_related('user').order_by('role', 'joined_at')
    return Response(FamilyMembershipSerializer(ms, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def family_invite_user(request, family_id):
    family, _ = _get_family_access(request.user, family_id, 'owner')
    if not family:
        return Response({'error': "Seul le propriétaire peut inviter."}, status=403)
    email = (request.data.get('email') or '').strip().lower()
    role = request.data.get('role', 'editor')
    if role not in ('owner', 'editor', 'viewer'):
        return Response({'error': "Rôle invalide."}, status=400)
    if not email:
        return Response({'error': "Email requis."}, status=400)
    try:
        invited_user = User.objects.get(email__iexact=email)
    except User.DoesNotExist:
        inv = FamilyInvite.objects.create(
            family=family, email=email, role=role, invited_by=request.user,
        )
        return Response({
            'status': 'pending_signup',
            'message': f"{email} n'a pas de compte. Invitation enregistrée.",
            'token': str(inv.token),
        }, status=201)
    if FamilyMembership.objects.filter(family=family, user=invited_user).exists():
        return Response({'error': "Cet utilisateur est déjà membre."}, status=400)
    FamilyMembership.objects.create(family=family, user=invited_user, role=role)
    return Response({
        'status': 'added',
        'username': invited_user.username,
        'role': role,
    }, status=201)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def family_accept_invite(request):
    token = request.data.get('token')
    try:
        inv = FamilyInvite.objects.get(token=token, accepted=False)
    except FamilyInvite.DoesNotExist:
        return Response({'error': "Invitation invalide."}, status=404)
    if inv.email.lower() != (request.user.email or '').lower():
        return Response({'error': "Invitation non destinée à vous."}, status=403)
    FamilyMembership.objects.get_or_create(
        family=inv.family, user=request.user, defaults={'role': inv.role},
    )
    inv.accepted = True
    inv.accepted_by = request.user
    inv.accepted_at = timezone.now()
    inv.save()
    return Response({'status': 'ok', 'family_id': inv.family.id})


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def family_remove_user(request, family_id, user_id):
    family, _ = _get_family_access(request.user, family_id, 'owner')
    if not family:
        return Response({'error': "Accès refusé."}, status=403)
    if user_id == request.user.id:
        return Response({'error': "Vous ne pouvez pas vous retirer."}, status=400)
    FamilyMembership.objects.filter(family=family, user_id=user_id).delete()
    return Response({'status': 'ok'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def family_tree(request, family_id):
    family, _ = _get_family_access(request.user, family_id, 'viewer')
    if not family:
        return Response({'error': "Accès refusé."}, status=403)
    members = list(family.family_members.prefetch_related('parents', 'spouses', 'children'))
    serializer = FamilyMemberSerializer(members, many=True, context={'request': request})
    roots = [m for m in members if not m.parents.exists()]
    root_id = None
    if roots:
        roots.sort(key=lambda m: m.children.count(), reverse=True)
        root_id = roots[0].id
    elif members:
        root_id = members[0].id
    return Response({
        'family': FamilySerializer(family, context={'request': request}).data,
        'members': serializer.data,
        'root_id': root_id,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def family_stats(request, family_id):
    family, _ = _get_family_access(request.user, family_id, 'viewer')
    if not family:
        return Response({'error': "Accès refusé."}, status=403)
    qs = family.family_members.all()
    total = qs.count()
    return Response({
        'total_members': total,
        'generations': qs.values('generation').distinct().count() if total else 0,
        'living_members': qs.filter(is_living=True).count(),
        'males': qs.filter(gender='M').count(),
        'females': qs.filter(gender='F').count(),
        'photos_count': qs.exclude(photo='').exclude(photo__isnull=True).count(),
        'users_count': family.memberships.count(),
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def family_search(request, family_id):
    family, _ = _get_family_access(request.user, family_id, 'viewer')
    if not family:
        return Response({'error': "Accès refusé."}, status=403)
    q = (request.query_params.get('q') or '').strip()
    filters = {
        'gender': request.query_params.get('gender'),
        'living': (
            True if request.query_params.get('living') == 'true'
            else False if request.query_params.get('living') == 'false'
            else None
        ),
        'min_gen': request.query_params.get('min_gen'),
        'max_gen': request.query_params.get('max_gen'),
    }
    qs = search_family(family, q, filters)
    return Response({
        'query': q,
        'count': qs.count(),
        'results': FamilyMemberSerializer(qs, many=True, context={'request': request}).data,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def family_relationship(request, family_id):
    family, _ = _get_family_access(request.user, family_id, 'viewer')
    if not family:
        return Response({'error': "Accès refusé."}, status=403)
    from_id = request.query_params.get('from')
    to_id = request.query_params.get('to')
    if not from_id or not to_id:
        return Response({'error': "Paramètres 'from' et 'to' requis."}, status=400)
    try:
        result = find_relationship(family, int(from_id), int(to_id))
    except ValueError:
        return Response({'error': "IDs invalides."}, status=400)
    if not result:
        return Response({'error': "Membre(s) introuvable(s)."}, status=404)
    return Response(result)


# ════════════════════════════════════════════════════════════════
# CINETPAY — PAIEMENT GÉNÉALOGIE
# ════════════════════════════════════════════════════════════════

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def init_genealogy_payment(request):
    user = request.user
    profile = getattr(user, 'profile', None)
    if user_has_paid_genealogy(user):
        return Response(
            {'error': "Vous avez déjà accès à la généalogie."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    api_key = getattr(settings, 'CINETPAY_API_KEY', '')
    site_id = getattr(settings, 'CINETPAY_SITE_ID', '')
    api_url = getattr(
        settings, 'CINETPAY_API_URL',
        'https://api-checkout.cinetpay.com/v2/payment',
    )
    if not api_key or not site_id:
        return Response(
            {'error': "CinetPay non configuré."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    transaction_id = f"GENEALOGY-{user.id}-{int(timezone.now().timestamp())}"
    frontend_url = getattr(settings, 'FRONTEND_URL', 'https://www.me-inelect-online.cm')
    notify_url = request.build_absolute_uri('/api/payments/notify-genealogy/')
    payload = {
        'apikey': api_key,
        'site_id': site_id,
        'transaction_id': transaction_id,
        'amount': 100,
        'currency': 'XAF',
        'description': 'Accès Généalogie ME INELECT',
        'return_url': f"{frontend_url}/genealogie?paid=1",
        'notify_url': notify_url,
        'customer_name': user.username,
        'customer_email': user.email,
        'customer_phone_number': (
            profile.telephone if profile and profile.telephone else '+237658138176'
        ),
        'customer_address': (
            profile.adresse if profile and profile.adresse else 'Yaoundé'
        ),
        'customer_city': (
            profile.ville if profile and profile.ville else 'Yaoundé'
        ),
        'customer_country': 'CM',
        'customer_state': 'CM',
        'customer_zip_code': (
            profile.code_postal if profile and profile.code_postal else '00000'
        ),
        'channels': 'ALL',
        'lang': 'fr',
    }
    try:
        response = requests.post(api_url, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        return Response(
            {'error': f"Erreur de communication avec CinetPay : {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    if str(data.get('code')) != '201':
        return Response(
            {
                'error': data.get('message', "Échec de l'initialisation CinetPay."),
                'details': data,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
    payment_data = data.get('data', {})
    return Response({
        'payment_url': payment_data.get('payment_url'),
        'payment_token': payment_data.get('payment_token'),
        'transaction_id': transaction_id,
    })


@api_view(['POST'])
@permission_classes([AllowAny])
def cinetpay_notify_genealogy(request):
    transaction_id = (
        request.data.get('cpm_trans_id')
        or request.data.get('transaction_id')
    )
    if not transaction_id:
        return Response(
            {'error': "transaction_id manquant."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not str(transaction_id).startswith('GENEALOGY-'):
        return Response({'ok': True, 'skipped': True})
    api_key = getattr(settings, 'CINETPAY_API_KEY', '')
    site_id = getattr(settings, 'CINETPAY_SITE_ID', '')
    if not api_key or not site_id:
        return Response(
            {'error': "CinetPay non configuré."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    try:
        check = requests.post(
            'https://api-checkout.cinetpay.com/v2/payment/check',
            json={
                'apikey': api_key,
                'site_id': site_id,
                'transaction_id': transaction_id,
            },
            timeout=30,
        )
        check.raise_for_status()
        check_data = check.json()
    except requests.RequestException as exc:
        return Response(
            {'error': f"Vérification CinetPay échouée : {exc}"},
            status=status.HTTP_502_BAD_GATEWAY,
        )
    payment_status = check_data.get('data', {}).get('status')
    if payment_status not in ('ACCEPTED', 'SUCCESS', '00'):
        return Response({
            'ok': False,
            'status': payment_status,
            'message': 'Paiement non confirmé.',
        })
    try:
        user_id = int(str(transaction_id).split('-')[1])
    except (IndexError, ValueError):
        return Response(
            {'error': "transaction_id malformé."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        user = User.objects.get(id=user_id)
        profile = user.profile
    except (User.DoesNotExist, Exception):
        return Response(
            {'error': "Utilisateur ou profil introuvable."},
            status=status.HTTP_404_NOT_FOUND,
        )
    if not profile.is_genealogy_subscriber:
        profile.is_genealogy_subscriber = True
        profile.can_access_genealogy = True
        profile.genealogy_payment_date = timezone.now()
        profile.save(update_fields=[
            'is_genealogy_subscriber',
            'can_access_genealogy',
            'genealogy_payment_date',
        ])
    return Response({
        'ok': True,
        'message': f"Accès généalogie activé pour {user.username}.",
    })

    # ════════════════════════════════════════════════════════════════
# MERGE — Fusion manuelle de 2 membres (doublons)
# ════════════════════════════════════════════════════════════════

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def merge_members(request):
    """
    POST /api/genealogy/members/merge/
    Body: {"source_id": 12, "target_id": 5}
    Fusionne source dans target : transfère relations, enrichit, supprime source.
    """
    source_id = request.data.get('source_id')
    target_id = request.data.get('target_id')

    if not source_id or not target_id:
        return Response({'error': "source_id et target_id requis."}, status=400)
    if int(source_id) == int(target_id):
        return Response({'error': "Impossible de fusionner un membre avec lui-même."}, status=400)

    try:
        source = FamilyMember.objects.get(id=source_id)
        target = FamilyMember.objects.get(id=target_id)
    except FamilyMember.DoesNotExist:
        return Response({'error': "Membre introuvable."}, status=404)

    if source.family_id != target.family_id:
        return Response({'error': "Membres de familles différentes."}, status=400)

    # Vérifier accès à la famille
    if not FamilyMembership.objects.filter(family=source.family, user=request.user).exists():
        return Response({'error': "Accès refusé."}, status=403)

    with transaction.atomic():
        # Transfert parents
        for p in source.parents.all():
            if p.id != target.id:
                target.parents.add(p)
        # Transfert conjoints
        for s in source.spouses.all():
            if s.id != target.id:
                target.spouses.add(s)
        # Transfert enfants
        for c in source.children.all():
            if c.id != target.id:
                target.children.add(c)
        # Enrichir target
        for field in ['birth_date', 'birth_place', 'death_date', 'death_place', 'biography', 'maiden_name', 'photo']:
            if not getattr(target, field) and getattr(source, field):
                setattr(target, field, getattr(source, field))
        target.save()
        # Supprimer source
        source.delete()
        # Recalculer générations
        recalculate_generations(target.family)

    return Response({
        'status': 'ok',
        'target_id': target.id,
        'message': f"Fusionné dans {target.first_name} {target.last_name}",
    })


# ════════════════════════════════════════════════════════════════
# ⭐ PHASE 5.3 — Recherche inter-familles + Contact + Public toggle
# ════════════════════════════════════════════════════════════════

from .models import SpouseLink, ParentChildLink, ContactRequest


# ─── Toggle public/privé d'une famille ──────────────────────────
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def toggle_family_public(request, family_id):
    """POST /api/genealogy/families/:id/toggle-public/
    Body: {"is_public": true/false, "public_alias": "...", "allow_contact": true/false}
    """
    family, membership = _get_family_access(request.user, family_id, 'owner')
    if not family:
        return Response(
            {'error': "Seul le propriétaire peut modifier la visibilité."},
            status=403,
        )

    if 'is_public' in request.data:
        family.is_public = bool(request.data['is_public'])
    if 'public_alias' in request.data:
        family.public_alias = (request.data['public_alias'] or '')[:200]
    if 'allow_contact' in request.data:
        family.allow_contact = bool(request.data['allow_contact'])

    family.save(update_fields=['is_public', 'public_alias', 'allow_contact'])

    return Response({
        'family_id': family.id,
        'is_public': family.is_public,
        'public_alias': family.public_alias,
        'allow_contact': family.allow_contact,
    })


# ─── Recherche identité dans toutes les familles publiques ──────
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def search_identity_view(request):
    """POST /api/genealogy/search-identity/
    Body: {"first_name": "Jean", "last_name": "Ebalé",
           "birth_year": 1972, "birth_place": "Yaoundé", "region": "Cameroun"}
    """
    if not user_has_genealogy_access(request.user):
        return Response({'error': "Accès refusé."}, status=403)

    first_name = (request.data.get('first_name') or '').strip()
    last_name = (request.data.get('last_name') or '').strip()
    birth_place = (request.data.get('birth_place') or '').strip()
    region = (request.data.get('region') or '').strip()

    if not (first_name or last_name):
        return Response(
            {'error': "Nom ou prénom requis pour la recherche."},
            status=400,
        )

    birth_year = request.data.get('birth_year')
    try:
        birth_year = int(birth_year) if birth_year else None
    except (ValueError, TypeError):
        birth_year = None

    results = search_identity(
        request.user, first_name, last_name, birth_year,
        birth_place, region,
    )

    return Response({
        'query': {
            'first_name': first_name,
            'last_name': last_name,
            'birth_year': birth_year,
            'birth_place': birth_place,
            'region': region,
        },
        'count': len(results),
        'results': results,
    })


# ─── Envoyer une demande de contact à une famille publique ──────
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_contact_request(request, family_id):
    """POST /api/genealogy/families/:id/contact-request/
    Body: {"target_family_id": 5, "message": "Bonjour...",
           "matched_member_from": 12, "matched_member_to": 7,
           "match_score": 87.5}
    """
    family, membership = _get_family_access(request.user, family_id, 'editor')
    if not family:
        return Response(
            {'error': "Vous devez être éditeur ou propriétaire de votre famille."},
            status=403,
        )

    target_family_id = request.data.get('target_family_id')
    message = (request.data.get('message') or '').strip()

    if not target_family_id:
        return Response({'error': "target_family_id requis."}, status=400)
    if len(message) < 10:
        return Response(
            {'error': "Le message doit contenir au moins 10 caractères."},
            status=400,
        )

    try:
        target_family = Family.objects.get(id=target_family_id, is_public=True)
    except Family.DoesNotExist:
        return Response(
            {'error': "Famille cible introuvable ou non publique."},
            status=404,
        )

    if target_family.id == family.id:
        return Response(
            {'error': "Vous ne pouvez pas contacter votre propre famille."},
            status=400,
        )

    if not target_family.allow_contact:
        return Response(
            {'error': "Cette famille n'accepte pas les demandes de contact."},
            status=400,
        )

    if ContactRequest.objects.filter(
        from_family=family, to_family=target_family, status='pending',
    ).exists():
        return Response(
            {'error': "Une demande de contact est déjà en attente."},
            status=400,
        )

    try:
        match_score = float(request.data.get('match_score', 0) or 0)
    except (ValueError, TypeError):
        match_score = 0.0

    cr = ContactRequest.objects.create(
        from_family=family,
        to_family=target_family,
        from_user=request.user,
        matched_member_from_id=request.data.get('matched_member_from'),
        matched_member_to_id=request.data.get('matched_member_to'),
        match_score=match_score,
        message=message,
    )

    return Response({
        'id': cr.id,
        'status': cr.status,
        'message': "Demande envoyée. La famille cible sera notifiée.",
    }, status=201)


# ─── Mes demandes (reçues + envoyées) ───────────────────────────
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_contact_requests(request):
    """GET /api/genealogy/contact-requests/"""
    family_ids = list(FamilyMembership.objects.filter(
        user=request.user,
    ).values_list('family_id', flat=True))

    received = ContactRequest.objects.filter(
        to_family_id__in=family_ids,
    ).select_related(
        'from_family', 'to_family', 'matched_member_from',
        'matched_member_to', 'from_user',
    ).order_by('-created_at')[:50]

    sent = ContactRequest.objects.filter(
        from_family_id__in=family_ids,
    ).select_related(
        'from_family', 'to_family', 'matched_member_from',
        'matched_member_to', 'from_user',
    ).order_by('-created_at')[:50]

    def serialize(cr, direction):
        return {
            'id': cr.id,
            'direction': direction,
            'from_family': {
                'id': cr.from_family.id,
                'name': cr.from_family.public_alias or cr.from_family.name,
            },
            'to_family': {
                'id': cr.to_family.id,
                'name': cr.to_family.public_alias or cr.to_family.name,
            },
            'from_username': cr.from_user.username,
            'matched_member_from': str(cr.matched_member_from) if cr.matched_member_from else None,
            'matched_member_to': str(cr.matched_member_to) if cr.matched_member_to else None,
            'match_score': cr.match_score,
            'message': cr.message,
            'status': cr.status,
            'response_message': cr.response_message,
            'created_at': cr.created_at.isoformat(),
            'responded_at': cr.responded_at.isoformat() if cr.responded_at else None,
        }

    return Response({
        'received': [serialize(c, 'received') for c in received],
        'sent': [serialize(c, 'sent') for c in sent],
    })


# ─── Répondre à une demande de contact ──────────────────────────
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def respond_contact_request(request, request_id):
    """POST /api/genealogy/contact-requests/:id/respond/
    Body: {"action": "accept"|"decline", "response_message": "..."}
    """
    try:
        cr = ContactRequest.objects.get(id=request_id)
    except ContactRequest.DoesNotExist:
        return Response({'error': "Demande introuvable."}, status=404)

    if not FamilyMembership.objects.filter(
        family=cr.to_family, user=request.user, role='owner',
    ).exists():
        return Response(
            {'error': "Seul le propriétaire de la famille cible peut répondre."},
            status=403,
        )

    if cr.status != 'pending':
        return Response(
            {'error': "Cette demande a déjà été traitée."},
            status=400,
        )

    action = request.data.get('action')
    if action not in ('accept', 'decline'):
        return Response(
            {'error': "action doit être 'accept' ou 'decline'."},
            status=400,
        )

    cr.status = 'accepted' if action == 'accept' else 'declined'
    cr.response_message = request.data.get('response_message', '')[:2000]
    cr.responded_at = timezone.now()
    cr.save(update_fields=['status', 'response_message', 'responded_at'])

    return Response({
        'id': cr.id,
        'status': cr.status,
        'message': f"Demande {'acceptée' if action == 'accept' else 'refusée'}.",
    })    