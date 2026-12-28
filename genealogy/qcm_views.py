# genealogy/qcm_views.py
from datetime import date, datetime

from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    FamilyMember, Family, FamilyMembership, QcmSubmission,
    recalculate_generations, get_or_create_personal_family,
)
from .qcm_serializers import QcmSubmissionSerializer


# ─── Helpers ─────────────────────────────────────────────

def _parse_date(value):
    """Accepte 'YYYY-MM-DD', 'DD/MM/YYYY', ou int (année seule) → date ou None."""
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
    """Récupère une sous-dict non-vide."""
    v = data.get(key) if isinstance(data, dict) else None
    return v if isinstance(v, dict) else {}


def _create_member(family, owner, data, gender, default_last_name='', default_is_living=True):
    """Crée un FamilyMember depuis un dict QCM. Retourne (member, created_bool)."""
    if not data or not (data.get('first_name') or '').strip():
        return None, False

    first_name = (data.get('first_name') or '').strip()
    last_name = (data.get('last_name') or default_last_name or '').strip()

    birth_date = (
        _parse_date(data.get('birth_date'))
        or _parse_date(data.get('birth_year'))
    )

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
    return member, True


# ─── GET /api/genealogy/qcm/current/ ────────────────────

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def qcm_current(request):
    """Retourne le brouillon QCM courant (ou en crée un nouveau)."""
    family = get_or_create_personal_family(request.user)

    draft = QcmSubmission.objects.filter(
        user=request.user, family=family, status='draft',
    ).order_by('-created_at').first()

    if not draft:
        draft = QcmSubmission.objects.create(
            user=request.user, family=family, data={}, current_level=1,
        )

    return Response(QcmSubmissionSerializer(draft).data)


# ─── POST /api/genealogy/qcm/save/ ──────────────────────

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def qcm_save(request):
    """
    Autosave d'un brouillon.
    Body: {"submission_id": "<uuid>", "current_level": 2, "data": {...}}
    """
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
        sub = QcmSubmission.objects.create(
            user=request.user, family=family, data={},
        )

    if 'data' in request.data:
        sub.data = request.data['data'] or {}
    if 'current_level' in request.data:
        try:
            sub.current_level = int(request.data['current_level'])
        except (ValueError, TypeError):
            pass
    sub.save()

    return Response(QcmSubmissionSerializer(sub).data)


# ─── POST /api/genealogy/qcm/submit/ ────────────────────

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def qcm_submit(request):
    """
    Soumet le QCM et génère l'arbre (transaction atomique).
    Body: {"data": {...}, "family_id": optional}
    """
    data = request.data.get('data') or {}
    if not isinstance(data, dict):
        return Response({'error': "Le champ 'data' doit être un objet JSON."}, status=400)

    self_data = _clean(data, 'self')
    if not self_data.get('first_name') or not self_data.get('last_name'):
        return Response(
            {'error': "Les informations 'self' (prénom + nom) sont obligatoires."},
            status=400,
        )

    # Récupérer la famille (soit family_id fourni, soit famille perso)
    family_id = request.data.get('family_id')
    if family_id:
        try:
            family = Family.objects.get(id=family_id, memberships__user=request.user)
        except Family.DoesNotExist:
            return Response({'error': "Famille introuvable."}, status=404)
    else:
        family = get_or_create_personal_family(request.user)

    # Transaction atomique : si une étape plante, rien n'est créé
    try:
        with transaction.atomic():
            created_ids = _generate_tree_from_qcm(request.user, family, data)
    except ValueError as e:
        return Response({'error': str(e)}, status=400)
    except Exception as e:
        return Response({'error': f"Erreur génération : {e}"}, status=500)

    # Marquer la soumission
    sub = QcmSubmission.objects.create(
        user=request.user,
        family=family,
        data=data,
        status='generated',
        generated_at=timezone.now(),
        generated_member_ids=created_ids,
    )

    return Response({
        'submission_id': str(sub.submission_id),
        'family_id': family.id,
        'created_count': len(created_ids),
        'created_member_ids': created_ids,
        'message': f"Arbre généré avec {len(created_ids)} membre(s).",
    }, status=201)


# ─── Génération arbre depuis QCM ────────────────────────

def _generate_tree_from_qcm(user, family, data):
    """Crée tous les FamilyMember depuis les 4 niveaux du QCM. Retourne les IDs."""
    created_ids = []
    self_data = _clean(data, 'self')

    # ── Niveau 1 : SELF ──────────────────────────────────
    self_member, ok = _create_member(
        family, user, self_data,
        gender=self_data.get('gender', 'O'),
        default_is_living=True,
    )
    if not ok or not self_member:
        raise ValueError("self: prénom/nom requis.")
    created_ids.append(self_member.id)

    # ── Niveau 2 : PARENTS ───────────────────────────────
    parents = _clean(data, 'parents')
    father, _ = _create_member(
        family, user, _clean(parents, 'father'),
        gender='M',
        default_last_name=self_member.last_name,
        default_is_living=True,
    )
    mother, _ = _create_member(
        family, user, _clean(parents, 'mother'),
        gender='F',
        default_last_name='',
        default_is_living=True,
    )

    if father:
        self_member.parents.add(father)
        created_ids.append(father.id)
    if mother:
        self_member.parents.add(mother)
        created_ids.append(mother.id)
    if father and mother:
        father.spouses.add(mother)

    # ── Niveau 3 : GRANDS-PARENTS ────────────────────────
    gp = _clean(data, 'grandparents')

    pgf, _ = _create_member(
        family, user, _clean(gp, 'paternal_grandfather'),
        gender='M', default_last_name=(father.last_name if father else self_member.last_name),
        default_is_living=False,
    )
    pgm, _ = _create_member(
        family, user, _clean(gp, 'paternal_grandmother'),
        gender='F', default_is_living=False,
    )
    if father and pgf:
        father.parents.add(pgf); created_ids.append(pgf.id)
    if father and pgm:
        father.parents.add(pgm); created_ids.append(pgm.id)
    if pgf and pgm:
        pgf.spouses.add(pgm)

    mgf, _ = _create_member(
        family, user, _clean(gp, 'maternal_grandfather'),
        gender='M', default_last_name=(mother.maiden_name or mother.last_name if mother else ''),
        default_is_living=False,
    )
    mgm, _ = _create_member(
        family, user, _clean(gp, 'maternal_grandmother'),
        gender='F', default_is_living=False,
    )
    if mother and mgf:
        mother.parents.add(mgf); created_ids.append(mgf.id)
    if mother and mgm:
        mother.parents.add(mgm); created_ids.append(mgm.id)
    if mgf and mgm:
        mgf.spouses.add(mgm)

    # ── Niveau 4 : ARRIÈRE-GRANDS-PARENTS ────────────────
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
        gg, _ = _create_member(
            family, user, _clean(ggp, key),
            gender=gender,
            default_last_name=child.last_name,
            default_is_living=False,
        )
        if gg:
            child.parents.add(gg)
            created_ids.append(gg.id)

    # Recalcul des générations
    recalculate_generations(family)

    return created_ids