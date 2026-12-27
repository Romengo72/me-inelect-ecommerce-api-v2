# genealogy/services.py
from collections import defaultdict, deque


def build_family_graph(family):
    """Graphe non-orienté : {member_id: [(relation, other_id), ...]}"""
    graph = defaultdict(list)
    members = family.family_members.prefetch_related('parents', 'spouses', 'children')

    for m in members:
        for parent in m.parents.all():
            graph[m.id].append(('parent', parent.id))
            graph[parent.id].append(('child', m.id))
        for spouse in m.spouses.all():
            graph[m.id].append(('spouse', spouse.id))

    return graph


def find_shortest_path(graph, start_id, end_id, max_depth=12):
    """BFS — retourne [(relation, next_id), ...] ou None."""
    if start_id == end_id:
        return []
    visited = {start_id}
    queue = deque([(start_id, [])])
    while queue:
        cur, path = queue.popleft()
        if len(path) >= max_depth:
            continue
        for rel, nid in graph.get(cur, []):
            if nid in visited:
                continue
            new_path = path + [(rel, nid)]
            if nid == end_id:
                return new_path
            visited.add(nid)
            queue.append((nid, new_path))
    return None


def classify_relationship(path):
    """Traduit un chemin en libellé français de parenté."""
    if not path:
        return "Soi-même"
    rels = [r for r, _ in path]

    # Direct
    if rels == ['parent']:
        return "Parent"
    if rels == ['child']:
        return "Enfant"
    if rels == ['spouse']:
        return "Conjoint(e)"

    # 2 pas
    if rels == ['parent', 'parent']:
        return "Grand-parent"
    if rels == ['child', 'child']:
        return "Petit-enfant"
    if rels == ['parent', 'child'] or rels == ['child', 'parent']:
        return "Frère / Sœur"
    if rels in (['parent', 'spouse'], ['spouse', 'parent']):
        return "Beau-parent (par alliance)"
    if rels in (['child', 'spouse'], ['spouse', 'child']):
        return "Belle-fille / Beau-fils (par alliance)"
    if rels == ['spouse', 'spouse']:
        return "Conjoint(e) du conjoint(e)"

    # 3 pas
    if rels == ['parent', 'parent', 'parent']:
        return "Arrière-grand-parent"
    if rels == ['child', 'child', 'child']:
        return "Arrière-petit-enfant"
    if rels == ['parent', 'parent', 'child']:
        return "Oncle / Tante"
    if rels == ['child', 'child', 'parent']:
        return "Neveu / Nièce"

    # 4 pas — cousins
    ups = rels.count('parent')
    downs = rels.count('child')
    if ups == 2 and downs == 2:
        return "Cousin(e) germain(e)"
    if ups == 3 and downs == 3:
        return "Cousin(e) issu(e) de germain"

    # Générique
    spouse_n = rels.count('spouse')
    parts = []
    if ups:
        parts.append(f"{ups} génération(s) au-dessus")
    if downs:
        parts.append(f"{downs} génération(s) en dessous")
    if spouse_n:
        parts.append(f"{spouse_n} alliance(s)")
    return "Lien : " + ", ".join(parts) if parts else "Lien éloigné"


def find_common_ancestor(family, a_id, b_id):
    members = {m.id: m for m in family.family_members.prefetch_related('parents')}
    
    def ancestors(mid):
        # ⭐ self inclus à distance 0 (fix bug common_ancestor null)
        res = {mid: 0}
        queue = deque([(mid, 0)])
        seen = {mid}
        while queue:
            cur, dist = queue.popleft()
            m = members.get(cur)
            if not m:
                continue
            for parent in m.parents.all():
                if parent.id not in seen:
                    seen.add(parent.id)
                    res[parent.id] = dist + 1
                    queue.append((parent.id, dist + 1))
        return res

    a_anc = ancestors(a_id)
    b_anc = ancestors(b_id)
    common = set(a_anc) & set(b_anc)
    if not common:
        return None

    # Pour éviter de retourner A ou B lui-même si pas pertinent :
    # on garde tous les candidats mais on trie par distance totale
    best_id = min(common, key=lambda cid: a_anc[cid] + b_anc[cid])
    return {
        'id': best_id,
        'name': str(members[best_id]),
        'distance_a': a_anc[best_id],
        'distance_b': b_anc[best_id],
    }


def find_relationship(family, a_id, b_id):
    """Analyse complète d'un lien de parenté."""
    members = {m.id: m for m in family.family_members.all()}
    if a_id not in members or b_id not in members:
        return None

    graph = build_family_graph(family)
    path = find_shortest_path(graph, a_id, b_id)
    if not path:
        return {'found': False, 'message': "Aucun lien de parenté trouvé."}

    label = classify_relationship(path)
    path_members = [{'id': a_id, 'name': str(members[a_id])}]
    for rel, nid in path:
        path_members.append({
            'id': nid,
            'name': str(members[nid]),
            'relation_from_previous': rel,
        })

    common = find_common_ancestor(family, a_id, b_id)
    return {
        'found': True,
        'degree': len(path),
        'label': label,
        'path': path_members,
        'common_ancestor': common,
    }


def search_family(family, query, filters=None):
    """Recherche avancée dans une famille."""
    qs = family.family_members.all()
    if query:
        from django.db.models import Q
        qs = qs.filter(
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(biography__icontains=query) |
            Q(birth_place__icontains=query)
        )
    if filters:
        if filters.get('gender'):
            qs = qs.filter(gender=filters['gender'])
        if filters.get('living') is not None:
            qs = qs.filter(is_living=filters['living'])
        if filters.get('min_gen'):
            qs = qs.filter(generation__gte=int(filters['min_gen']))
        if filters.get('max_gen'):
            qs = qs.filter(generation__lte=int(filters['max_gen']))
    return qs.order_by('generation', 'last_name', 'first_name')