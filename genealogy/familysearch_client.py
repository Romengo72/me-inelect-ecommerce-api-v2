# genealogy/familysearch_client.py
# ⭐ v2 : POST /platform/searches + fallback multi-endpoints + diagnostic
import os
import requests
from datetime import date

from django.utils import timezone

FS_CLIENT_ID = os.getenv('FAMILYSEARCH_CLIENT_ID', '')
FS_CLIENT_SECRET = os.getenv('FAMILYSEARCH_CLIENT_SECRET', '')
FS_TOKEN_URL = 'https://ident.familysearch.org/cis-web/oauth2/v3/token'
FS_API_BASE = 'https://api.familysearch.org/platform'

_token_cache = {'token': None, 'expires_at': 0}
_last_error = {'message': None, 'time': None, 'url': None, 'status': None}


def is_configured():
    return bool(FS_CLIENT_ID and FS_CLIENT_SECRET)


def get_last_error():
    """Retourne la dernière erreur pour diagnostic dans le panneau admin."""
    return dict(_last_error)


def _log_error(url, status, message):
    _last_error['url'] = url
    _last_error['status'] = status
    _last_error['message'] = message
    _last_error['time'] = timezone.now()
    print(f'[FamilySearch] {status} {url} : {message}')


def get_access_token():
    global _token_cache
    now = timezone.now().timestamp()
    if _token_cache['token'] and now < _token_cache['expires_at'] - 60:
        return _token_cache['token']

    try:
        response = requests.post(
            FS_TOKEN_URL,
            data={
                'grant_type': 'client_credentials',
                'client_id': FS_CLIENT_ID,
                'client_secret': FS_CLIENT_SECRET,
            },
            timeout=15,
        )
        if response.status_code != 200:
            _log_error(FS_TOKEN_URL, response.status_code,
                       f"Token échoué : {response.text[:200]}")
            raise Exception(f"Token HTTP {response.status_code}")
        data = response.json()
        _token_cache['token'] = data['access_token']
        _token_cache['expires_at'] = now + data.get('expires_in', 3600)
        return _token_cache['token']
    except Exception as e:
        _log_error(FS_TOKEN_URL, 'exception', str(e))
        raise


def _parse_year(value):
    if not value:
        return None
    try:
        s = str(value).strip()
        for sep in ('-', '/', ' '):
            if sep in s:
                s = s.split(sep)[0]
                break
        year = int(s)
        if 1000 < year < 2100:
            return year
    except (ValueError, TypeError):
        pass
    return None


def _parse_gedcomx_response(data):
    """
    Parse la réponse FamilySearch (peut être GedcomX JSON ou Atom).
    Retourne une liste de dicts standardisés.
    """
    results = []

    # Structure classique : { "entries": [ { "content": { "gedcomx": { "persons": [...] } } } ] }
    # Ou : { "results": [ ... ] }
    entries = data.get('entries') or data.get('results') or []

    for entry in entries:
        try:
            # Cas 1 : GedcomX
            content = entry.get('content', {}).get('gedcomx', {})
            persons = content.get('persons', [])

            if not persons:
                # Cas 2 : result direct
                if 'person' in entry:
                    persons = [entry['person']]
                elif 'name' in entry:
                    persons = [entry]

            for person in persons:
                result = _extract_person(person)
                if result:
                    results.append(result)
        except Exception as exc:
            print(f'[FamilySearch] Parse entry error: {exc}')
            continue

    return results


def _extract_person(person):
    """Extrait les données d'un objet person GedcomX."""
    if not isinstance(person, dict):
        return None

    # Nom
    names = person.get('names', [])
    given, surname = '', ''
    if names:
        name_forms = names[0].get('nameForms', [])
        if name_forms:
            for part in name_forms[0].get('parts', []):
                ptype = part.get('type', '')
                if 'Given' in ptype:
                    given = part.get('value', '')
                elif 'Surname' in ptype:
                    surname = part.get('value', '')
    # Fallback : 'name' direct
    if not given and not surname and person.get('name'):
        full = str(person['name']).strip()
        parts = full.split(' ', 1)
        given = parts[0] if parts else ''
        surname = parts[1] if len(parts) > 1 else ''

    # Genre
    gender_obj = person.get('gender', {})
    gender_type = gender_obj.get('type', '') if isinstance(gender_obj, dict) else ''
    if 'Male' in gender_type:
        gender = 'M'
    elif 'Female' in gender_type:
        gender = 'F'
    else:
        gender = 'O'

    # Faits (naissance, décès)
    birth_year = None
    birth_place = ''
    death_year = None
    death_place = ''

    for fact in person.get('facts', []):
        ftype = fact.get('type', '')
        date_obj = fact.get('date', {}) or {}
        place_obj = fact.get('place', {}) or {}

        if 'Birth' in ftype:
            yr = _parse_year(date_obj.get('original') or date_obj.get('formal'))
            if yr:
                birth_year = yr
            birth_place = place_obj.get('original', '') or ''
        elif 'Death' in ftype:
            yr = _parse_year(date_obj.get('original') or date_obj.get('formal'))
            if yr:
                death_year = yr
            death_place = place_obj.get('original', '') or ''

    fs_id = person.get('id', '')
    fs_url = (
        f"https://www.familysearch.org/tree/person/details/{fs_id}"
        if fs_id else ''
    )

    if not given and not surname:
        return None

    return {
        'first_name': given,
        'last_name': surname,
        'birth_date': date(birth_year, 1, 1) if birth_year else None,
        'birth_place': birth_place,
        'death_date': date(death_year, 1, 1) if death_year else None,
        'death_place': death_place,
        'gender': gender,
        'biography': '',
        'source': 'familysearch',
        'source_record_id': fs_id,
        'source_url': fs_url,
        'raw_data': {
            'fs_id': fs_id,
            'name_obj': names[0] if names else None,
            'gender_type': gender_type,
        },
    }


def search_person(first_name, last_name, birth_year=None, birth_place=None, limit=5):
    """
    Recherche une personne dans FamilySearch.
    
    ⭐ v2 : essaie POST /platform/searches (bon endpoint v2), 
    puis fallback GET /platform/tree/search.
    Retourne [] en cas d'erreur (pas de crash).
    """
    if not is_configured():
        return []

    try:
        token = get_access_token()
    except Exception as e:
        print(f'[FamilySearch] Token indisponible : {e}')
        return []

    headers = {
        'Authorization': f'Bearer {token}',
        'Accept': 'application/json',
        'Content-Type': 'application/json',
    }

    # ─── ESSAI 1 : POST /searches (FamilySearch v2)
    try:
        criteria = {}
        if first_name:
            criteria['givenName'] = first_name
        if last_name:
            criteria['surname'] = last_name
        if birth_year:
            criteria['birthLikeDate'] = {'original': str(birth_year)}
        if birth_place:
            criteria['birthLikePlace'] = {'original': birth_place}
        criteria['count'] = limit

        url = f'{FS_API_BASE}/searches'
        response = requests.post(
            url,
            json={'searches': [criteria]},
            headers=headers,
            timeout=15,
        )

        if response.status_code == 200:
            data = response.json()
            results = _parse_gedcomx_response(data)
            if results:
                print(f'[FamilySearch] POST /searches → {len(results)} résultats')
                return results
            else:
                print(f'[FamilySearch] POST /searches → 0 résultat')
                return []
        else:
            _log_error(url, response.status_code,
                       response.text[:200])

    except requests.RequestException as exc:
        _log_error(f'{FS_API_BASE}/searches', 'exception', str(exc))

    # ─── ESSAI 2 : GET /tree/search (fallback)
    try:
        params = {
            'q.givenName': first_name or '',
            'q.surname': last_name or '',
            'count': limit,
        }
        if birth_year:
            params['q.birthLikeDate'] = str(birth_year)
        if birth_place:
            params['q.birthLikePlace'] = birth_place

        url = f'{FS_API_BASE}/tree/search'
        response = requests.get(
            url,
            params=params,
            headers={
                'Authorization': f'Bearer {token}',
                'Accept': 'application/json',
            },
            timeout=15,
        )

        if response.status_code == 200:
            data = response.json()
            results = _parse_gedcomx_response(data)
            print(f'[FamilySearch] GET /tree/search → {len(results)} résultats')
            return results
        else:
            _log_error(url, response.status_code, response.text[:200])

    except requests.RequestException as exc:
        _log_error(f'{FS_API_BASE}/tree/search', 'exception', str(exc))

    # ─── Aucun endpoint n'a marché → fallback propre
    print('[FamilySearch] Aucun endpoint disponible — retour vide')
    return []


def test_connection():
    """
    Fonction de diagnostic pour l'admin.
    Teste le token + les 2 endpoints et retourne un rapport.
    """
    report = {
        'configured': is_configured(),
        'token': {'ok': False, 'error': None},
        'endpoint_searches': {'status': None, 'ok': False},
        'endpoint_tree_search': {'status': None, 'ok': False},
    }

    if not is_configured():
        return report

    # Test token
    try:
        token = get_access_token()
        report['token']['ok'] = True
    except Exception as e:
        report['token']['error'] = str(e)
        return report

    headers = {
        'Authorization': f'Bearer {token}',
        'Accept': 'application/json',
        'Content-Type': 'application/json',
    }

    # Test POST /searches
    try:
        r = requests.post(
            f'{FS_API_BASE}/searches',
            json={'searches': [{'givenName': 'John', 'surname': 'Smith', 'count': 1}]},
            headers=headers,
            timeout=10,
        )
        report['endpoint_searches']['status'] = r.status_code
        report['endpoint_searches']['ok'] = r.status_code == 200
    except Exception as e:
        report['endpoint_searches']['status'] = f'exception: {e}'

    # Test GET /tree/search
    try:
        r = requests.get(
            f'{FS_API_BASE}/tree/search',
            params={'q.givenName': 'John', 'q.surname': 'Smith', 'count': 1},
            headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'},
            timeout=10,
        )
        report['endpoint_tree_search']['status'] = r.status_code
        report['endpoint_tree_search']['ok'] = r.status_code == 200
    except Exception as e:
        report['endpoint_tree_search']['status'] = f'exception: {e}'

    return report