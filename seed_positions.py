# seed_positions.py
"""Script de seed des postes ME INELECT — à exécuter via python manage.py shell < seed_positions.py"""
from comptes.models import JobPosition

positions = [
    ('Comptable', 'Finances', 1, {
        'can_view_finances': True, 'can_manage_orders': True,
        'can_view_visitors': True, 'can_access_chat': True,
    }),
    ('Responsable Restaurant', 'Restauration', 2, {
        'can_manage_orders': True, 'can_manage_messages': True,
        'can_access_chat': True,
    }),
    ('Responsable Me_Shop', 'Boutique', 3, {
        'can_manage_orders': True, 'can_manage_clients': True,
        'can_manage_messages': True, 'can_access_chat': True,
    }),
    ('Responsable Généalogie', 'Généalogie', 4, {
        'can_manage_clients': True, 'can_manage_messages': True,
        'can_access_chat': True,
    }),
    ('Responsable Langues', 'Formation', 5, {
        'can_manage_messages': True, 'can_manage_news': True,
        'can_access_chat': True,
    }),
    ('Responsable Voyage', 'Voyage', 6, {
        'can_manage_messages': True, 'can_manage_news': True,
        'can_access_chat': True,
    }),
    ('Responsable Import/Export', 'Logistique', 7, {
        'can_manage_messages': True, 'can_manage_news': True,
        'can_access_chat': True,
    }),
    ('Responsable Russie', 'Moscou', 8, {
        'can_manage_messages': True, 'can_manage_news': True,
        'can_access_chat': True,
    }),
    ('Community Manager', 'Communication', 9, {
        'can_manage_news': True, 'can_manage_ads': True,
        'can_manage_ticker': True, 'can_access_chat': True,
    }),
    ('Chargé de clientèle', 'Support', 10, {
        'can_manage_messages': True, 'can_manage_clients': True,
        'can_access_chat': True,
    }),
    ('Support Technique', 'IT', 11, {
        'can_manage_messages': True, 'can_access_chat': True,
    }),
    ('Gestionnaire (accès complet)', 'Direction', 12, {
        'can_view_finances': True, 'can_manage_orders': True,
        'can_manage_clients': True, 'can_manage_messages': True,
        'can_manage_news': True, 'can_manage_ads': True,
        'can_manage_ticker': True, 'can_manage_employees': True,
        'can_access_chat': True, 'can_view_visitors': True,
    }),
]

for name, service, order, perms in positions:
    pos, created = JobPosition.objects.update_or_create(
        name=name,
        defaults={'service': service, 'order': order, **perms, 'is_active': True}
    )
    icon = "✅" if created else "🔄"
    print(f"{icon} {name} ({service})")

print(f"\n⭐ Total : {JobPosition.objects.count()} postes")