# genealogy/models.py
from django.conf import settings
from django.db import models


class FamilyMember(models.Model):
    """
    Un membre de l'arbre généalogique.
    
    Chaque membre appartient à UN utilisateur (owner).
    Les relations parents/conjoints/enfants sont stockées via ManyToMany :
      - parents  : symétrique=False → A.parents=[B] ⇒ B.children=[A]
      - spouses  : symétrique=True  → A.spouses=[B] ⇔ B.spouses=[A]
    """

    GENDER_CHOICES = [
        ('M', 'Homme'),
        ('F', 'Femme'),
        ('O', 'Autre'),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='family_members',
        verbose_name='Propriétaire',
    )

    first_name = models.CharField('Prénom', max_length=120)
    last_name = models.CharField('Nom', max_length=120)
    maiden_name = models.CharField(
        'Nom de jeune fille', max_length=120, blank=True, null=True
    )
    gender = models.CharField(
        'Genre', max_length=1, choices=GENDER_CHOICES, default='M'
    )

    birth_date = models.DateField('Date de naissance', null=True, blank=True)
    death_date = models.DateField('Date de décès', null=True, blank=True)
    birth_place = models.CharField(
        'Lieu de naissance', max_length=200, blank=True, null=True
    )
    death_place = models.CharField(
        'Lieu de décès', max_length=200, blank=True, null=True
    )

    photo = models.ImageField(
        'Photo', upload_to='genealogy/photos/', null=True, blank=True
    )
    biography = models.TextField('Biographie', blank=True, null=True)

    is_living = models.BooleanField('Vivant(e)', default=True)

    parents = models.ManyToManyField(
        'self',
        symmetrical=False,
        related_name='children',
        blank=True,
        verbose_name='Parents',
    )
    spouses = models.ManyToManyField(
        'self',
        symmetrical=True,
        blank=True,
        verbose_name='Conjoint(e)s',
    )

    biometric_enrolled = models.BooleanField('Biométrie activée', default=False)
    biometric_embedding = models.TextField(
        'Empreinte faciale (chiffrée)', blank=True, null=True
    )

    generation = models.IntegerField('Génération', default=0)

    created_at = models.DateTimeField('Créé le', auto_now_add=True)
    updated_at = models.DateTimeField('Modifié le', auto_now=True)

    class Meta:
        verbose_name = 'Membre de famille'
        verbose_name_plural = 'Membres de famille'
        ordering = ['generation', 'last_name', 'first_name']
        indexes = [
            models.Index(fields=['owner', 'last_name']),
            models.Index(fields=['owner', 'generation']),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def parent_ids(self):
        return list(self.parents.values_list('id', flat=True))

    @property
    def spouse_ids(self):
        return list(self.spouses.values_list('id', flat=True))

    @property
    def children_ids(self):
        return list(self.children.values_list('id', flat=True))


def recalculate_generations(user):
    """
    Recalcule la génération de TOUS les membres d'un utilisateur.
    
    Algorithme :
      - Racine (aucun parent) → génération 0
      - Enfant → génération = max(parents.generation) + 1
      - Détection de cycles (filet de sécurité)
    
    Appelée après chaque create/update/delete structurel.
    """
    members = list(
        FamilyMember.objects.filter(owner=user).prefetch_related('parents')
    )
    generation_map = {}
    visiting = set()

    def calc_generation(member):
        if member.id in generation_map:
            return generation_map[member.id]
        if member.id in visiting:
            return 0
        visiting.add(member.id)

        parents = list(member.parents.all())
        if not parents:
            gen = 0
        else:
            gen = max(calc_generation(p) for p in parents) + 1

        generation_map[member.id] = gen
        visiting.discard(member.id)
        return gen

    for member in members:
        calc_generation(member)

    to_update = []
    for member in members:
        new_gen = generation_map.get(member.id, 0)
        if member.generation != new_gen:
            member.generation = new_gen
            to_update.append(member)

    if to_update:
        FamilyMember.objects.bulk_update(to_update, ['generation'])