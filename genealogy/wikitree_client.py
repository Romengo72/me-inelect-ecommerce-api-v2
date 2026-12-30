# genealogy/wikitree_client.py
# ⭐ Phase 5.4 — Client WikiTree (stub — extension future)
import requests


def is_configured():
    """WikiTree est gratuit et ouvert, pas de credentials requis.
    Retourne True pour indiquer que le client est prêt.
    """
    return True


def search_person(first_name, last_name, limit=5):
    """
    WikiTree n'a pas d'API publique de recherche textuelle fiable.
    Le stub retourne [] — prêt pour extension future (via scraping HTML
    ou via leur nouvelle API si elle sort).
    """
    return []

    # ─── Exemple d'extension future ──────────────────────────
    # try:
    #     response = requests.get(
    #         'https://www.wikitree.com/index.php',
    #         params={
    #             'title': 'Special:Search',
    #             'q': f'{first_name} {last_name}',
    #         },
    #         timeout=10,
    #     )
    #     ... parser le HTML ...
    # except requests.RequestException:
    #     return []