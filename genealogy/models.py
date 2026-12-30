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
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='families_created',
    )
    created_at = models.DateTimeField('Créée le', auto_now_add=True)
    updated_at = models.DateTimeField('Modifiée le', auto_now=True)

    # ⭐ Phase 5.3 — visibilité publique
    is_public = models.BooleanField(
        'Visible dans la recherche publique', default=False,
    )
    public_alias = models.CharField(
        'Alias public', max_length=200, blank=True,
    )
    allow_contact = models.BooleanField(
        'Accepte les demandes de contact', default=True,
    )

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

# ══════════════════════════════════════════════════════════════════
# ⭐ PHASE 5.3 — Polygamie + Reconnaissance + Recherche inter-familles
# ══════════════════════════════════════════════════════════════════


# ─── Ajouter à Family : `is_public`, `public_alias`, `allow_contact` ───
# ⚠️ Ces 3 champs doivent être ajoutés DANS la classe Family existante.
# Localise la fin de la classe Family et ajoute ces 3 lignes juste avant `def save(self, ...)` :
#
#     is_public = models.BooleanField('Visible dans la recherche publique', default=False)
#     public_alias = models.CharField('Alias public', max_length=200, blank=True,
#                                      help_text='Nom affiché dans la recherche (peut être anonymisé)')
#     allow_contact = models.BooleanField('Accepte les demandes de contact', default=True)


class SpouseLink(models.Model):
    """Métadonnées relation conjugale — adapté à la POLYGAMIE africaine.
    
    - Une personne peut avoir plusieurs conjoints (M2M `spouses` existant)
    - Chaque lien porte : type de mariage, rang (1ère épouse / 2ème), statut
    """
    MARRIAGE_TYPE = [
        ('civil', 'Mariage civil'),
        ('customary', 'Mariage coutumier'),
        ('religious', 'Mariage religieux'),
        ('cohabitation', 'Union libre'),
        ('partner', 'Partenariat'),
    ]
    
    family = models.ForeignKey(
        'Family', on_delete=models.CASCADE, related_name='spouse_links',
    )
    person = models.ForeignKey(
        'FamilyMember', on_delete=models.CASCADE,
        related_name='spouse_links_as_person',
    )
    spouse = models.ForeignKey(
        'FamilyMember', on_delete=models.CASCADE,
        related_name='spouse_links_as_spouse',
    )
    
    marriage_type = models.CharField(
        'Type de mariage', max_length=20, choices=MARRIAGE_TYPE, default='civil',
    )
    rank = models.IntegerField(
        'Rang (polygamie)', default=1,
        help_text='1ère épouse/époux, 2ème, 3ème...',
    )
    is_active = models.BooleanField('Union active', default=True)
    is_divorced = models.BooleanField('Divorcé(e)', default=False)
    start_date = models.DateField('Début union', null=True, blank=True)
    end_date = models.DateField('Fin union', null=True, blank=True)
    notes = models.TextField('Notes', blank=True)
    
    class Meta:
        verbose_name = 'Relation conjugale'
        verbose_name_plural = 'Relations conjugales'
        unique_together = ('person', 'spouse')
        indexes = [
            models.Index(fields=['family', 'person']),
            models.Index(fields=['family', 'spouse']),
        ]
    
    def __str__(self):
        return f"{self.person} ↔ {self.spouse} ({self.marriage_type}, rang {self.rank})"


class ParentChildLink(models.Model):
    """Métadonnées filiation — adapté aux situations africaines :
    
    - Biologique reconnu (acte de naissance)
    - Biologique NON reconnu (enfant hors mariage non déclaré)
    - Adopté (adoption simple ou plénière)
    - Enfant du conjoint (belle-fille / beau-fils, non biologiquement lié)
    - Contesté (conflit d'héritage)
    """
    RELATION_TYPE = [
        ('biological', 'Biologique'),
        ('adopted', 'Adopté(e)'),
        ('step', 'Enfant du conjoint'),
        ('foster', 'Famille d\'accueil'),
        ('unknown', 'Filiation inconnue'),
    ]
    RECOGNITION_STATUS = [
        ('recognized', 'Reconnu(e)'),
        ('unrecognized', 'Non reconnu(e)'),
        ('pending', 'Reconnaissance en attente'),
        ('contested', 'Contesté(e)'),
    ]
    
    family = models.ForeignKey(
        'Family', on_delete=models.CASCADE, related_name='parent_child_links',
    )
    parent = models.ForeignKey(
        'FamilyMember', on_delete=models.CASCADE, related_name='links_as_parent',
    )
    child = models.ForeignKey(
        'FamilyMember', on_delete=models.CASCADE, related_name='links_as_child',
    )
    
    relation_type = models.CharField(
        'Type de filiation', max_length=20, choices=RELATION_TYPE, default='biological',
    )
    recognition_status = models.CharField(
        'Statut de reconnaissance', max_length=20,
        choices=RECOGNITION_STATUS, default='recognized',
    )
    recognition_date = models.DateField('Date de reconnaissance', null=True, blank=True)
    legal_document = models.URLField(
        'Acte / Document légal (scan)', max_length=500, blank=True,
        help_text='URL Cloudinary du scan (acte de naissance, jugement)',
    )
    is_disputed = models.BooleanField(
        'Contesté (conflit d\'héritage)', default=False,
    )
    notes = models.TextField('Notes', blank=True)
    
    class Meta:
        verbose_name = 'Lien parent-enfant'
        verbose_name_plural = 'Liens parent-enfant'
        unique_together = ('parent', 'child')
        indexes = [
            models.Index(fields=['family', 'parent']),
            models.Index(fields=['family', 'child']),
        ]
    
    def __str__(self):
        return f"{self.parent} → {self.child} ({self.relation_type}, {self.recognition_status})"


class ContactRequest(models.Model):
    """Demande de mise en relation entre deux familles (après match identité)."""
    STATUS = [
        ('pending', 'En attente'),
        ('accepted', 'Acceptée'),
        ('declined', 'Refusée'),
    ]
    
    from_family = models.ForeignKey(
        'Family', on_delete=models.CASCADE, related_name='contact_requests_sent',
    )
    to_family = models.ForeignKey(
        'Family', on_delete=models.CASCADE, related_name='contact_requests_received',
    )
    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='contact_requests_sent',
    )
    
    matched_member_from = models.ForeignKey(
        'FamilyMember', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='contact_matches_from',
    )
    matched_member_to = models.ForeignKey(
        'FamilyMember', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='contact_matches_to',
    )
    match_score = models.FloatField('Score de similarité (%)', default=0)
    
    message = models.TextField('Message', max_length=2000)
    status = models.CharField('Statut', max_length=20, choices=STATUS, default='pending')
    
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    response_message = models.TextField('Réponse', blank=True)
    
    class Meta:
        verbose_name = 'Demande de contact'
        verbose_name_plural = 'Demandes de contact'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.from_family.name} → {self.to_family.name} ({self.status})"        

    # ══════════════════════════════════════════════════════════════════
# ⭐ PHASE 5.4 — AI AGGREGATOR (FamilySearch + WikiTree)
# ══════════════════════════════════════════════════════════════════


class AIResearchJob(models.Model):
    """Une session de recherche IA (déclenchée par l'usager)."""
    STATUS = [
        ('pending', 'En attente'),
        ('running', 'En cours'),
        ('completed', 'Terminé'),
        ('failed', 'Échoué'),
    ]
    family = models.ForeignKey(
        Family, on_delete=models.CASCADE, related_name='research_jobs',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='research_jobs',
    )
    status = models.CharField(
        'Statut', max_length=20, choices=STATUS, default='pending',
    )
    progress = models.IntegerField('Progression (%)', default=0)
    current_step = models.CharField(
        'Étape courante', max_length=200, blank=True, default='',
    )
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField('Erreur', blank=True, default='')
    sources_queried = models.JSONField(
        'Sources interrogées', default=list, blank=True,
    )
    members_found_count = models.IntegerField('Membres trouvés', default=0)
    discoveries_count = models.IntegerField('Découvertes', default=0)
    auto_added_count = models.IntegerField('Ajoutés auto', default=0)

    class Meta:
        verbose_name = 'Recherche IA'
        verbose_name_plural = 'Recherches IA'
        ordering = ['-started_at']

    def __str__(self):
        return f"Job #{self.id} — {self.family.name} ({self.status})"


class AIDiscovery(models.Model):
    """
    Une découverte faite par l'IA dans une base externe.
    
    ⭐ Philosophie : ce n'est PAS une suggestion à valider.
    C'est une INFORMATION DE DÉCOUVERTE.
    - confidence >= 85% : auto-ajoutée à l'arbre
    - confidence < 85% : affichée comme info (pas ajoutée, mais visible)
    """
    job = models.ForeignKey(
        AIResearchJob, on_delete=models.CASCADE, related_name='discoveries',
    )
    family = models.ForeignKey(
        Family, on_delete=models.CASCADE, related_name='ai_discoveries',
    )

    # ─── Personne trouvée
    first_name = models.CharField('Prénom', max_length=120)
    last_name = models.CharField('Nom', max_length=120)
    birth_date = models.DateField('Date de naissance', null=True, blank=True)
    birth_place = models.CharField('Lieu de naissance', max_length=200, blank=True, default='')
    death_date = models.DateField('Date de décès', null=True, blank=True)
    death_place = models.CharField('Lieu de décès', max_length=200, blank=True, default='')
    gender = models.CharField('Genre', max_length=1, blank=True, default='O')
    biography = models.TextField('Biographie', blank=True, default='')

    # ─── Lien avec un membre de la famille
    related_to_member = models.ForeignKey(
        FamilyMember, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ai_discoveries',
    )
    relationship_type = models.CharField(
        'Type de relation', max_length=50, blank=True, default='parent',
    )

    # ─── Confiance + source
    confidence = models.FloatField('Confiance (%)', default=0)
    source = models.CharField('Source', max_length=50)  # 'familysearch', 'wikitree'
    source_url = models.URLField('URL source', max_length=500, blank=True, default='')
    source_record_id = models.CharField(
        'ID enregistrement source', max_length=200, blank=True, default='',
    )
    raw_data = models.JSONField('Données brutes', default=dict, blank=True)

    # ─── État (auto-ajout)
    added_to_tree = models.BooleanField('Ajoutée à l\'arbre', default=False)
    added_member = models.ForeignKey(
        FamilyMember, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='from_discovery',
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Découverte IA'
        verbose_name_plural = 'Découvertes IA'
        ordering = ['-confidence']
        indexes = [
            models.Index(fields=['family', 'source']),
            models.Index(fields=['family', 'confidence']),
        ]

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.source}, {self.confidence}%)"