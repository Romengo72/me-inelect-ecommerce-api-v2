# genealogy/models.py
from django.conf import settings
from django.db import models
from django.utils.text import slugify
import uuid


class Family(models.Model):
    name = models.CharField('Nom de la famille', max_length=200)
    slug = models.SlugField('Slug', unique=True, max_length=250)
    description = models.TextField('Description', blank=True, null=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='families_created',
    )
    created_at = models.DateTimeField('Créée le', auto_now_add=True)
    updated_at = models.DateTimeField('Modifiée le', auto_now=True)

    class Meta:
        verbose_name = 'Famille'
        verbose_name_plural = 'Familles'
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:200] or 'famille'
            slug = base
            i = 1
            while Family.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{i}"
                i += 1
            self.slug = slug
        super().save(*args, **kwargs)


class FamilyMembership(models.Model):
    ROLE_CHOICES = [
        ('owner', 'Propriétaire'),
        ('editor', 'Éditeur'),
        ('viewer', 'Lecteur'),
    ]
    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='family_memberships',
    )
    role = models.CharField('Rôle', max_length=20, choices=ROLE_CHOICES, default='viewer')
    joined_at = models.DateTimeField('Rejoint le', auto_now_add=True)

    class Meta:
        unique_together = ('family', 'user')
        verbose_name = 'Adhésion famille'
        verbose_name_plural = 'Adhésions familles'

    def __str__(self):
        return f"{self.user.username} → {self.family.name} ({self.role})"


class FamilyInvite(models.Model):
    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name='invites')
    email = models.EmailField('Email invité')
    role = models.CharField(max_length=20, choices=FamilyMembership.ROLE_CHOICES, default='editor')
    token = models.UUIDField('Token', default=uuid.uuid4, unique=True)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
        related_name='invites_sent',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    accepted = models.BooleanField(default=False)
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='invites_accepted',
    )
    accepted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Invitation famille'
        verbose_name_plural = 'Invitations familles'


class FamilyMember(models.Model):
    GENDER_CHOICES = [
        ('M', 'Homme'),
        ('F', 'Femme'),
        ('O', 'Autre'),
    ]

    family = models.ForeignKey(
        Family, on_delete=models.CASCADE, related_name='family_members',
        null=True, blank=True, verbose_name='Famille',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='family_members_created',
        verbose_name='Créateur',
    )

    first_name = models.CharField('Prénom', max_length=120)
    last_name = models.CharField('Nom', max_length=120)
    maiden_name = models.CharField('Nom de jeune fille', max_length=120, blank=True, null=True)
    gender = models.CharField('Genre', max_length=1, choices=GENDER_CHOICES, default='M')

    birth_date = models.DateField('Date de naissance', null=True, blank=True)
    death_date = models.DateField('Date de décès', null=True, blank=True)
    birth_place = models.CharField('Lieu de naissance', max_length=200, blank=True, null=True)
    death_place = models.CharField('Lieu de décès', max_length=200, blank=True, null=True)

    photo = models.URLField('Photo (URL)', max_length=500, blank=True, null=True)
    biography = models.TextField('Biographie', blank=True, null=True)

    is_living = models.BooleanField('Vivant(e)', default=True)

    parents = models.ManyToManyField(
        'self', symmetrical=False, related_name='children', blank=True,
    )
    spouses = models.ManyToManyField('self', symmetrical=True, blank=True)

    biometric_enrolled = models.BooleanField('Biométrie activée', default=False)
    biometric_embedding = models.TextField('Empreinte faciale (chiffrée)', blank=True, null=True)

    generation = models.IntegerField('Génération', default=0)

    created_at = models.DateTimeField('Créé le', auto_now_add=True)
    updated_at = models.DateTimeField('Modifié le', auto_now=True)

    class Meta:
        verbose_name = 'Membre de famille'
        verbose_name_plural = 'Membres de famille'
        ordering = ['generation', 'last_name', 'first_name']
        indexes = [
            models.Index(fields=['family', 'last_name']),
            models.Index(fields=['family', 'generation']),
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


def recalculate_generations(family):
    members = list(
        FamilyMember.objects.filter(family=family).prefetch_related('parents')
    )
    generation_map = {}
    visiting = set()

    def calc(m):
        if m.id in generation_map:
            return generation_map[m.id]
        if m.id in visiting:
            return 0
        visiting.add(m.id)
        parents = list(m.parents.all())
        gen = 0 if not parents else max(calc(p) for p in parents) + 1
        generation_map[m.id] = gen
        visiting.discard(m.id)
        return gen

    for m in members:
        calc(m)

    to_update = []
    for m in members:
        new_gen = generation_map.get(m.id, 0)
        if m.generation != new_gen:
            m.generation = new_gen
            to_update.append(m)
    if to_update:
        FamilyMember.objects.bulk_update(to_update, ['generation'])


def get_or_create_personal_family(user):
    family = Family.objects.filter(
        memberships__user=user, memberships__role='owner',
    ).first()
    if family:
        return family
    family = Family.objects.create(
        name=f"Famille de {user.username}",
        created_by=user,
    )
    FamilyMembership.objects.create(family=family, user=user, role='owner')
    return family


# ══════════════════════════════════════════════════════════════════
# ⭐ NOUVEAU — QCM GÉNÉALOGIQUE (Phase 5.1)
# ══════════════════════════════════════════════════════════════════

class QcmSubmission(models.Model):
    """Soumission du questionnaire généalogique (4 niveaux)."""
    STATUS_CHOICES = [
        ('draft', 'Brouillon'),
        ('submitted', 'Soumis'),
        ('generated', 'Arbre généré'),
    ]

    submission_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='qcm_submissions',
    )
    family = models.ForeignKey(
        Family, on_delete=models.CASCADE,
        related_name='qcm_submissions',
    )
    current_level = models.IntegerField('Niveau courant', default=1)
    status = models.CharField('Statut', max_length=20, choices=STATUS_CHOICES, default='draft')

    data = models.JSONField('Données QCM', default=dict)

    generated_at = models.DateTimeField('Arbre généré le', null=True, blank=True)
    generated_member_ids = models.JSONField('IDs membres générés', default=list)

    created_at = models.DateTimeField('Créé le', auto_now_add=True)
    updated_at = models.DateTimeField('Modifié le', auto_now=True)

    class Meta:
        verbose_name = 'Soumission QCM'
        verbose_name_plural = 'Soumissions QCM'
        ordering = ['-created_at']

    def __str__(self):
        return f"QCM {self.submission_id.hex[:8]} — {self.user.username} ({self.status})"