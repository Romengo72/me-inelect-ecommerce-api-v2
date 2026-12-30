# genealogy/ai_research_engine.py
# ⭐ Phase 5.4 — Orchestrateur pipeline IA
from difflib import SequenceMatcher

from django.utils import timezone

from .models import (
    AIResearchJob, AIDiscovery, FamilyMember, recalculate_generations,
)
from .familysearch_client import (
    search_person as fs_search, is_configured as fs_configured,
)
from .wikitree_client import (
    search_person as wt_search, is_configured as wt_configured,
)


def _similarity(a, b):
    if not a or not b:
        return 0.0
    return SequenceMatcher(
        None, str(a).lower().strip(), str(b).lower().strip(),
    ).ratio() * 100


def _score_discovery(discovery, target):
    """Score 0-100 basé sur nom + date + lieu."""
    scores = []
    weights = []

    # Prénom (poids 40)
    if discovery.get('first_name') and target.first_name:
        scores.append(_similarity(discovery['first_name'], target.first_name))
        weights.append(0.40)

    # Nom (poids 40)
    if discovery.get('last_name') and target.last_name:
        scores.append(_similarity(discovery['last_name'], target.last_name))
        weights.append(0.40)

    # Année de naissance (poids 15)
    if discovery.get('birth_date') and target.birth_date:
        diff = abs(discovery['birth_date'].year - target.birth_date.year)
        if diff == 0:
            scores.append(100)
        elif diff <= 2:
            scores.append(60)
        else:
            scores.append(0)
        weights.append(0.15)

    # Lieu (poids 5)
    if discovery.get('birth_place') and target.birth_place:
        scores.append(_similarity(discovery['birth_place'], target.birth_place))
        weights.append(0.05)

    if not scores:
        return 0.0

    total_weight = sum(weights)
    weighted = sum(s * w for s, w in zip(scores, weights)) / total_weight
    return round(weighted, 1)


def run_research(job, family_members):
    """
    Pipeline complet :
      1. Pour chaque membre de la famille, interroge les sources
      2. Filtre les découvertes (score >= 50%)
      3. Auto-ajoute celles avec confiance >= 85%
      4. Met à jour job.progress en temps réel
    """
    discoveries_created = []
    auto_added = 0

    job.status = 'running'
    job.current_step = 'Initialisation'
    job.progress = 5
    job.save()

    # Détecter sources disponibles
    sources = []
    if fs_configured():
        sources.append('familysearch')
    if wt_configured():
        sources.append('wikitree')

    if not sources:
        job.status = 'failed'
        job.error_message = (
            "Aucune source externe configurée. "
            "L'administrateur doit ajouter FAMILYSEARCH_CLIENT_ID et "
            "FAMILYSEARCH_CLIENT_SECRET dans les variables d'environnement."
        )
        job.save()
        return []

    job.sources_queried = sources
    job.save()

    # Nombre de requêtes à faire
    searchable = [
        m for m in family_members
        if m.first_name and m.last_name and len(m.first_name) >= 2 and len(m.last_name) >= 2
    ]
    total_queries = len(searchable) * len(sources)

    if total_queries == 0:
        job.status = 'completed'
        job.progress = 100
        job.current_step = 'Aucun membre avec nom/prénom complet à rechercher.'
        job.completed_at = timezone.now()
        job.save()
        return []

    completed_queries = 0

    for member in searchable:
        for source in sources:
            try:
                if source == 'familysearch':
                    results = fs_search(
                        first_name=member.first_name,
                        last_name=member.last_name,
                        birth_year=member.birth_date.year if member.birth_date else None,
                        birth_place=member.birth_place or '',
                        limit=5,
                    )
                elif source == 'wikitree':
                    results = wt_search(
                        first_name=member.first_name,
                        last_name=member.last_name,
                        limit=5,
                    )
                else:
                    results = []

                for res in results:
                    score = _score_discovery(res, member)
                    if score < 50:
                        continue

                    # Éviter doublons (même source + record_id)
                    record_id = res.get('source_record_id', '')
                    if record_id and AIDiscovery.objects.filter(
                        family=job.family, source=source, source_record_id=record_id,
                    ).exists():
                        continue

                    # Éviter auto-doublon (personne déjà dans l'arbre ?)
                    already_in_tree = FamilyMember.objects.filter(
                        family=job.family,
                        first_name__iexact=res.get('first_name', ''),
                        last_name__iexact=res.get('last_name', ''),
                    ).exists()
                    if already_in_tree:
                        continue

                    discovery = AIDiscovery.objects.create(
                        job=job,
                        family=job.family,
                        first_name=res.get('first_name', ''),
                        last_name=res.get('last_name', ''),
                        birth_date=res.get('birth_date'),
                        birth_place=res.get('birth_place', ''),
                        death_date=res.get('death_date'),
                        death_place=res.get('death_place', ''),
                        gender=res.get('gender', 'O'),
                        biography=res.get('biography', ''),
                        related_to_member=member,
                        relationship_type='parent',
                        confidence=score,
                        source=source,
                        source_url=res.get('source_url', ''),
                        source_record_id=record_id,
                        raw_data=res.get('raw_data', {}),
                    )
                    discoveries_created.append(discovery)

            except Exception as exc:
                print(f'[AI Research] Erreur {source} pour {member.first_name} {member.last_name}: {exc}')

            completed_queries += 1
            job.progress = min(5 + int((completed_queries / total_queries) * 85), 90)
            job.current_step = (
                f"Recherche {source} — {completed_queries}/{total_queries} "
                f"({len(discoveries_created)} découvertes)"
            )
            job.save()

    # ⭐ Auto-ajout des découvertes à confiance >= 85%
    job.current_step = 'Ajout automatique des découvertes fiables...'
    job.progress = 92
    job.save()

    for discovery in discoveries_created:
        if discovery.confidence >= 85 and not discovery.added_to_tree:
            try:
                member = FamilyMember.objects.create(
                    family=job.family,
                    owner=job.user,
                    first_name=discovery.first_name,
                    last_name=discovery.last_name,
                    birth_date=discovery.birth_date,
                    birth_place=discovery.birth_place or None,
                    death_date=discovery.death_date,
                    death_place=discovery.death_place or None,
                    gender=discovery.gender or 'O',
                    biography=discovery.biography or None,
                    is_living=(discovery.death_date is None),
                )
                if discovery.related_to_member:
                    discovery.related_to_member.parents.add(member)
                discovery.added_to_tree = True
                discovery.added_member = member
                discovery.save()
                auto_added += 1
            except Exception as exc:
                print(f'[AI Research] Auto-add échoué pour {discovery.first_name}: {exc}')

    recalculate_generations(job.family)

    job.status = 'completed'
    job.progress = 100
    job.current_step = (
        f"Terminé — {len(discoveries_created)} découvertes, "
        f"{auto_added} ajoutées automatiquement"
    )
    job.completed_at = timezone.now()
    job.members_found_count = len(discoveries_created)
    job.discoveries_count = len(discoveries_created)
    job.auto_added_count = auto_added
    job.save()

    return discoveries_created