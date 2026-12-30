# genealogy/search_identity.py
# ⭐ Phase 5.3 — Recherche identité inter-familles (fuzzy matching)
from difflib import SequenceMatcher

from .models import Family, FamilyMember, FamilyMembership


def _similar(a, b, threshold=0.75):
    """Score de similarité entre 2 chaînes (0.0 à 1.0)."""
    if not a or not b:
        return 0.0
    a_n = str(a).lower().strip()
    b_n = str(b).lower().strip()
    if a_n == b_n:
        return 1.0
    if a_n in b_n or b_n in a_n:
        return 0.85
    return SequenceMatcher(None, a_n, b_n).ratio()


def search_identity(user, first_name='', last_name='', birth_year=None,
                     birth_place='', region='', min_score=60.0):
    """
    Cherche un individu dans TOUTES les familles publiques (sauf celles de l'user).
    
    Retourne une liste de matches triés par score décroissant :
      [{member_id, first_name, last_name, birth_year, birth_place,
        family_id, family_alias, score, matched_on}]
    
    ⚠️ Confidentialité :
      - N'expose JAMAIS l'email/téléphone de l'owner
      - N'expose JAMAIS l'arbre complet d'une autre famille
      - Seuls nom/prénom/année/lieu/alias famille sont visibles
      - Les familles doivent être `is_public=True` ET `allow_contact=True`
    """
    # Familles de l'user (à exclure des résultats)
    user_family_ids = set(
        FamilyMembership.objects.filter(user=user).values_list('family_id', flat=True)
    )
    
    candidates = FamilyMember.objects.filter(
        family__is_public=True,
        family__allow_contact=True,
    ).exclude(family_id__in=user_family_ids).select_related('family')[:2000]
    
    results = []
    for m in candidates:
        first_score = _similar(m.first_name, first_name, 0.70) if first_name else 0.5
        last_score = _similar(m.last_name, last_name, 0.75) if last_name else 0.5
        
        # Au moins un des deux doit matcher
        if first_name and first_score < 0.70:
            continue
        if last_name and last_score < 0.75:
            continue
        
        # Score de base
        if first_name and last_name:
            score = (first_score + last_score) / 2
        elif first_name:
            score = first_score
        elif last_name:
            score = last_score
        else:
            continue
        
        matched_on = []
        if first_score >= 0.70:
            matched_on.append('first_name')
        if last_score >= 0.75:
            matched_on.append('last_name')
        
        # Bonus birth_year
        if birth_year and m.birth_date:
            m_year = m.birth_date.year
            if m_year == birth_year:
                score += 0.15
                matched_on.append('birth_year_exact')
            elif abs(m_year - birth_year) <= 2:
                score += 0.05
                matched_on.append('birth_year_close')
        
        # Bonus birth_place
        if birth_place and m.birth_place:
            place_sim = _similar(m.birth_place, birth_place, 0.60)
            if place_sim >= 0.60:
                score += 0.10
                matched_on.append('birth_place')
        
        # Bonus region
        if region and m.birth_place:
            region_sim = _similar(m.birth_place, region, 0.60)
            if region_sim >= 0.60:
                score += 0.05
        
        score = min(score, 1.0) * 100
        
        if score >= min_score:
            results.append({
                'member_id': m.id,
                'first_name': m.first_name,
                'last_name': m.last_name,
                'gender': m.gender,
                'birth_year': m.birth_date.year if m.birth_date else None,
                'birth_place': m.birth_place,
                'generation': m.generation,
                'family_id': m.family_id,
                'family_alias': m.family.public_alias or m.family.name,
                'score': round(score, 1),
                'matched_on': matched_on,
                # ⚠️ PAS d'email, PAS d'owner_id, PAS d'arbre complet
            })
    
    results.sort(key=lambda x: -x['score'])
    return results[:20]