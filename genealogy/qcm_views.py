# genealogy/qcm_views.py
# ⭐ v4 : find_or_create avec fuzzy matching (évite doublons sur re-soumission)
from datetime import date, datetime
from difflib import SequenceMatcher

from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    FamilyMember, Family, FamilyMembership, QcmSubmission,
    SpouseLink, ParentChildLink,
    recalculate_generations, get_or_create_personal_family,
)
from .qcm_serializers import QcmSubmissionSerializer


def _parse_date(value):
    if not value:
        return None
    if isinstance(value, int):
        try:
            return date(value, 1, 1)
        except (ValueError, TypeError):
            return None
    s = str(value).strip()
    if not s:
        return None
    for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%Y'):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _clean(data, key):
    v = data.get(key) if isinstance(data, dict) else None
    return v if isinstance(v, dict) else {}


def _similar(a, b, threshold=0.70):
    """Fuzzy match : gère 'Jean' ~ 'Jean Barre', 'Roger' ~ 'Roger Brice'."""
    if not a or not b:
        return False
    a_n = str(a).lower().strip()
    b_n = str(b).lower().strip()
    if a_n == b_n:
        return True
    if a_n in b_n or b_n in a_n:
        return True
    return SequenceMatcher(None, a_n, b_n).ratio() >= threshold


def _find_fuzzy_match(family, first_name, last_name, birth_date):
    """Cherche un membre existant (fuzzy). Skip si birth_dates conflictuelles."""
    for m in FamilyMember.objects.filter(family=family):
        # Skip si dates de naissance conflictuelles
        if birth_date and m.birth_date and m.birth_date != birth_date:
            continue
        # Last name strict (0.85), first name fuzzy (0.70)
        if _similar(m.last_name, last_name, threshold=0.85) and \
           _similar(m.first_name, first_name, threshold=0.70):
            return m
    return None


def _find_or_create_member(family, owner, data, gender, default_last_name='', default_is_living=True):
    if not data or not (data.get('first_name') or '').strip():
        return None, False

    first_name = (data.get('first_name') or '').strip()
    last_name = (data.get('last_name') or default_last_name or '').strip()
    birth_date = _parse_date(data.get('birth_date')) or _parse_date(data.get('birth_year'))

    # 1) Exact match
    existing = FamilyMember.objects.filter(
        family=family,
        first_name__iexact=first_name,
        last_name__iexact=last_name,
    ).first()

    if existing and birth_date and existing.birth_date and existing.birth_date != birth_date:
        existing = None

    # 2) Fuzzy match si pas d'exact
    if not existing:
        existing = _find_fuzzy_match(family, first_name, last_name, birth_date)

    if existing:
        # Enrichir
        updated_fields = []
        if not existing.birth_date and birth_date:
            existing.birth_date = birth_date
            updated_fields.append('birth_date')
        if not existing.birth_place and data.get('birth_place'):
            existing.birth_place = data.get('birth_place')
            updated_fields.append('birth_place')
        if updated_fields:
            existing.save(update_fields=updated_fields)
        print(f'[QCM] Réutilisé (fuzzy): {existing.first_name} {existing.last_name} (id={existing.id})')
        return existing, False

    member = FamilyMember.objects.create(
        family=family,
        owner=owner,
        first_name=first_name,
        last_name=last_name,
        maiden_name=(data.get('maiden_name') or None),
        gender=gender,
        birth_date=birth_date,
        birth_place=(data.get('birth_place') or None),
        is_living=bool(data.get('is_living', default_is_living)),
    )
    print(f'[QCM] Créé: {member.first_name} {member.last_name} (id={member.id})')
    return member, True


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def qcm_current(request):
    family = get_or_create_personal_family(request.user)
    draft = QcmSubmission.objects.filter(
        user=request.user, family=family, status='draft',
    ).order_by('-created_at').first()
    if not draft:
        draft = QcmSubmission.objects.create(
            user=request.user, family=family, data={}, current_level=1,
        )
    return Response(QcmSubmissionSerializer(draft).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def qcm_save(request):
    sid = request.data.get('submission_id')
    family = get_or_create_personal_family(request.user)

    if sid:
        try:
            sub = QcmSubmission.objects.get(
                submission_id=sid, user=request.user, status='draft',
            )
        except QcmSubmission.DoesNotExist:
            return Response({'error': "Brouillon introuvable."}, status=404)
    else:
        sub = QcmSubmission.objects.create(user=request.user, family=family, data={})

    if 'data' in request.data:
        sub.data = request.data['data'] or {}
    if 'current_level' in request.data:
        try:
            sub.current_level = int(request.data['current_level'])
        except (ValueError, TypeError):
            pass
    sub.save()
    return Response(QcmSubmissionSerializer(sub).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def qcm_submit(request):
    data = request.data.get('data') or {}
    if not isinstance(data, dict):
        return Response({'error': "Le champ 'data' doit être un objet JSON."}, status=400)

    self_data = _clean(data, 'self')
    if not self_data.get('first_name') or not self_data.get('last_name'):
        return Response(
            {'error': "Les informations 'self' (prénom + nom) sont obligatoires."},
            status=400,
        )

    family_id = request.data.get('family_id')
    if family_id:
        try:
            family = Family.objects.get(id=family_id, memberships__user=request.user)
        except Family.DoesNotExist:
            return Response({'error': "Famille introuvable."}, status=404)
    else:
        family = get_or_create_personal_family(request.user)

    try:
        with transaction.atomic():
            created_ids, reused_ids = _generate_tree_from_qcm(request.user, family, data)
    except ValueError as e:
        return Response({'error': str(e)}, status=400)
    except Exception as e:
        return Response({'error': f"Erreur génération : {e}"}, status=500)

    sub = QcmSubmission.objects.create(
        user=request.user,
        family=family,
        data=data,
        status='generated',
        generated_at=timezone.now(),
        generated_member_ids=created_ids + reused_ids,
    )

    return Response({
        'submission_id': str(sub.submission_id),
        'family_id': family.id,
        'created_count': len(created_ids),
        'reused_count': len(reused_ids),
        'created_member_ids': created_ids + reused_ids,
        'message': f"Arbre mis à jour : {len(created_ids)} créé(s), {len(reused_ids)} réutilisé(s).",
    }, status=201)


def _generate_tree_from_qcm(user, family, data):
    created_ids = []
    reused_ids = []

    def track(member, created):
        if not member:
            return
        if created:
            created_ids.append(member.id)
        elif member.id not in reused_ids:
            reused_ids.append(member.id)

    # SELF
    self_data = _clean(data, 'self')
    self_member, created = _find_or_create_member(
        family, user, self_data,
        gender=self_data.get('gender', 'O'),
        default_is_living=True,
    )
    if not self_member:
        raise ValueError("self: prénom/nom requis.")
    track(self_member, created)

   # ⭐ PARTNERS (polygamie — liste)
    partners_data = data.get('partners') or []
    if isinstance(partners_data, dict):
        # compatibilité ancien format (partner singulier)
        partners_data = [partners_data]

    partner_members = []
    self_gender = self_data.get('gender', 'O')
    default_partner_gender = 'F' if self_gender == 'M' else ('M' if self_gender == 'F' else 'O')

    for p_idx, p_data in enumerate(partners_data):
        if not isinstance(p_data, dict) or not (p_data.get('first_name') or '').strip():
            continue
        p_member, c = _find_or_create_member(
            family, user, p_data,
            gender=p_data.get('gender', default_partner_gender),
            default_last_name=self_member.last_name,
            default_is_living=True,
        )
        if not p_member:
            continue

        self_member.spouses.add(p_member)

        # ⭐ Métadonnées mariage (SpouseLink)
        SpouseLink.objects.update_or_create(
            person=self_member, spouse=p_member,
            defaults={
                'family': family,
                'marriage_type': p_data.get('marriage_type', 'civil'),
                'rank': p_data.get('rank', p_idx + 1),
                'is_active': p_data.get('is_active', True),
                'is_divorced': p_data.get('is_divorced', False),
                'notes': p_data.get('notes', ''),
            },
        )
        SpouseLink.objects.update_or_create(
            person=p_member, spouse=self_member,
            defaults={
                'family': family,
                'marriage_type': p_data.get('marriage_type', 'civil'),
                'rank': 1,
                'is_active': p_data.get('is_active', True),
                'is_divorced': p_data.get('is_divorced', False),
            },
        )

        partner_members.append(p_member)
        track(p_member, c)

    # ⭐ CHILDREN (avec reconnaissance + lien au conjoint spécifique)
    children_data = data.get('children') or []
    if isinstance(children_data, list):
        for child_data in children_data:
            if not isinstance(child_data, dict):
                continue
            if not (child_data.get('first_name') or '').strip():
                continue

            child, c = _find_or_create_member(
                family, user, child_data,
                gender=child_data.get('gender', 'O'),
                default_last_name=self_member.last_name,
                default_is_living=True,
            )
            if not child:
                continue

            # ─── Reconnaissance nuancée
            recognition = child_data.get('recognition_status', 'recognized')
            is_adopted = bool(child_data.get('is_adopted', False)) or recognition == 'adopted'
            relation_type = 'adopted' if is_adopted else child_data.get('relation_type', 'biological')
            is_disputed = bool(child_data.get('is_disputed', False))

            # ─── Lien self → child
            child.parents.add(self_member)
            ParentChildLink.objects.update_or_create(
                parent=self_member, child=child,
                defaults={
                    'family': family,
                    'relation_type': relation_type,
                    'recognition_status': recognition if not is_adopted else 'recognized',
                    'is_disputed': is_disputed,
                    'notes': child_data.get('recognition_notes', ''),
                },
            )

            # ─── Lien conjoint spécifique → child (si partner_index fourni)
            p_idx = child_data.get('partner_index')
            chosen_partner = None
            if p_idx is not None and isinstance(p_idx, int):
                if 0 <= p_idx < len(partner_members):
                    chosen_partner = partner_members[p_idx]
            elif partner_members:
                # Par défaut : premier conjoint
                chosen_partner = partner_members[0]

            if chosen_partner:
                child.parents.add(chosen_partner)
                ParentChildLink.objects.update_or_create(
                    parent=chosen_partner, child=child,
                    defaults={
                        'family': family,
                        'relation_type': relation_type,
                        'recognition_status': recognition if not is_adopted else 'recognized',
                        'is_disputed': is_disputed,
                    },
                )

            track(child, c)

    # PARENTS
    parents = _clean(data, 'parents')
    father, c1 = _find_or_create_member(
        family, user, _clean(parents, 'father'),
        gender='M',
        default_last_name=self_member.last_name,
        default_is_living=True,
    )
    mother, c2 = _find_or_create_member(
        family, user, _clean(parents, 'mother'),
        gender='F', default_last_name='', default_is_living=True,
    )
    if father:
        self_member.parents.add(father); track(father, c1)
    if mother:
        self_member.parents.add(mother); track(mother, c2)
    if father and mother:
        father.spouses.add(mother)

    # GRANDPARENTS
    gp = _clean(data, 'grandparents')
    pgf, c1 = _find_or_create_member(
        family, user, _clean(gp, 'paternal_grandfather'),
        gender='M', default_last_name=(father.last_name if father else self_member.last_name),
        default_is_living=False,
    )
    pgm, c2 = _find_or_create_member(
        family, user, _clean(gp, 'paternal_grandmother'),
        gender='F', default_is_living=False,
    )
    if father and pgf:
        father.parents.add(pgf); track(pgf, c1)
    if father and pgm:
        father.parents.add(pgm); track(pgm, c2)
    if pgf and pgm:
        pgf.spouses.add(pgm)

    mgf, c1 = _find_or_create_member(
        family, user, _clean(gp, 'maternal_grandfather'),
        gender='M', default_last_name=(mother.maiden_name or mother.last_name if mother else ''),
        default_is_living=False,
    )
    mgm, c2 = _find_or_create_member(
        family, user, _clean(gp, 'maternal_grandmother'),
        gender='F', default_is_living=False,
    )
    if mother and mgf:
        mother.parents.add(mgf); track(mgf, c1)
    if mother and mgm:
        mother.parents.add(mgm); track(mgm, c2)
    if mgf and mgm:
        mgf.spouses.add(mgm)

    # GREAT-GRANDPARENTS
    ggp = _clean(data, 'great_grandparents')
    mapping = [
        ('paternal_grandfather_father', pgf, 'M'),
        ('paternal_grandfather_mother', pgf, 'F'),
        ('paternal_grandmother_father', pgm, 'M'),
        ('paternal_grandmother_mother', pgm, 'F'),
        ('maternal_grandfather_father', mgf, 'M'),
        ('maternal_grandfather_mother', mgf, 'F'),
        ('maternal_grandmother_father', mgm, 'M'),
        ('maternal_grandmother_mother', mgm, 'F'),
    ]
    for key, child, gender in mapping:
        if not child:
            continue
        gg, c = _find_or_create_member(
            family, user, _clean(ggp, key),
            gender=gender,
            default_last_name=child.last_name,
            default_is_living=False,
        )
        if gg:
            child.parents.add(gg)
            track(gg, c)

    recalculate_generations(family)
    return created_ids, reused_ids