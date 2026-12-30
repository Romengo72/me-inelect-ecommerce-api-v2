# genealogy/ai_views.py
# ⭐ v3 : aucune URL externe (FamilySearch dev portal a bougé - 404 confirmé)
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import AIResearchJob, AIDiscovery, FamilyMembership
from .ai_research_engine import run_research
from .familysearch_client import (
    is_configured as fs_configured, test_connection as fs_test, get_last_error,
)
from .wikitree_client import is_configured as wt_configured


def _has_family_access(user, family_id, min_role='editor'):
    try:
        membership = FamilyMembership.objects.get(
            family_id=family_id, user=user,
        )
    except FamilyMembership.DoesNotExist:
        return False
    order = {'viewer': 0, 'editor': 1, 'owner': 2}
    return order.get(membership.role, 0) >= order.get(min_role, 0)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ai_sources_status(request):
    """
    GET /api/genealogy/ai/sources/
    ⭐ v3 : pas de signup_url (les URLs changent trop souvent)
    """
    return Response({
        'familysearch': {
            'configured': fs_configured(),
            'name': 'FamilySearch',
            'description': '2 milliards de dossiers généalogiques mondiaux (gratuit)',
            # ⚠️ Pas de signup_url — l'admin doit contacter le support ME INELECT
        },
        'wikitree': {
            'configured': wt_configured(),
            'name': 'WikiTree',
            'description': '35M+ profils collaboratifs (gratuit)',
        },
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ai_diagnostic(request):
    """
    GET /api/genealogy/ai/diagnostic/ — test les sources (admin uniquement).
    Retourne le rapport complet du dernier test.
    """
    if not request.user.is_staff:
        return Response({'error': "Admin requis."}, status=403)

    try:
        fs_report = fs_test()
    except Exception as e:
        fs_report = {'configured': fs_configured(), 'error': str(e)}

    return Response({
        'familysearch': fs_report,
        'last_error': get_last_error(),
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def start_research(request, family_id):
    """POST /api/genealogy/families/:id/ai-research/"""
    if not _has_family_access(request.user, family_id, 'editor'):
        return Response(
            {'error': "Vous devez être éditeur ou propriétaire."}, status=403,
        )

    running = AIResearchJob.objects.filter(
        family_id=family_id, status__in=('pending', 'running'),
    ).first()
    if running:
        return Response({
            'error': "Une recherche est déjà en cours.",
            'job_id': running.id,
        }, status=400)

    from .models import FamilyMember
    members = list(FamilyMember.objects.filter(family_id=family_id))
    if not members:
        return Response({
            'error': "Ajoutez au moins un membre avant de lancer la recherche.",
        }, status=400)

    job = AIResearchJob.objects.create(
        family_id=family_id,
        user=request.user,
        status='pending',
    )

    try:
        run_research(job, members)
    except Exception as exc:
        job.status = 'failed'
        job.error_message = str(exc)
        job.save()
        return Response({
            'error': f"Recherche échouée : {exc}",
            'job_id': job.id,
        }, status=500)

    job.refresh_from_db()
    return Response({
        'job_id': job.id,
        'status': job.status,
        'progress': job.progress,
        'current_step': job.current_step,
        'sources_queried': job.sources_queried,
        'discoveries_count': job.discoveries_count,
        'members_found_count': job.members_found_count,
        'auto_added_count': job.auto_added_count,
        'error_message': job.error_message,
    }, status=201)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def job_status(request, family_id, job_id):
    """GET /api/genealogy/families/:id/ai-research/:job_id/"""
    if not _has_family_access(request.user, family_id, 'viewer'):
        return Response({'error': "Accès refusé."}, status=403)

    try:
        job = AIResearchJob.objects.get(id=job_id, family_id=family_id)
    except AIResearchJob.DoesNotExist:
        return Response({'error': "Job introuvable."}, status=404)

    return Response({
        'id': job.id,
        'status': job.status,
        'progress': job.progress,
        'current_step': job.current_step,
        'sources_queried': job.sources_queried,
        'discoveries_count': job.discoveries_count,
        'members_found_count': job.members_found_count,
        'auto_added_count': job.auto_added_count,
        'error_message': job.error_message,
        'started_at': job.started_at.isoformat(),
        'completed_at': job.completed_at.isoformat() if job.completed_at else None,
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_discoveries(request, family_id):
    """GET /api/genealogy/families/:id/ai-discoveries/?job_id=X"""
    if not _has_family_access(request.user, family_id, 'viewer'):
        return Response({'error': "Accès refusé."}, status=403)

    qs = AIDiscovery.objects.filter(
        family_id=family_id,
    ).select_related(
        'related_to_member', 'added_member', 'job',
    ).order_by('-confidence', '-created_at')

    job_id = request.query_params.get('job_id')
    if job_id:
        qs = qs.filter(job_id=job_id)

    discoveries = list(qs[:100])

    def serialize(d):
        return {
            'id': d.id,
            'first_name': d.first_name,
            'last_name': d.last_name,
            'birth_date': d.birth_date.isoformat() if d.birth_date else None,
            'birth_place': d.birth_place,
            'death_date': d.death_date.isoformat() if d.death_date else None,
            'death_place': d.death_place,
            'gender': d.gender,
            'biography': d.biography,
            'related_to_member': {
                'id': d.related_to_member.id,
                'name': f"{d.related_to_member.first_name} {d.related_to_member.last_name}",
            } if d.related_to_member else None,
            'relationship_type': d.relationship_type,
            'confidence': d.confidence,
            'source': d.source,
            'source_url': d.source_url,
            'added_to_tree': d.added_to_tree,
            'added_member_id': d.added_member.id if d.added_member else None,
            'created_at': d.created_at.isoformat(),
        }

    return Response({
        'count': len(discoveries),
        'discoveries': [serialize(d) for d in discoveries],
    })