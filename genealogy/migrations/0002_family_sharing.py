# genealogy/migrations/0002_family_sharing.py
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


def migrate_owners_to_families(apps, schema_editor):
    """Crée une Family personnelle pour chaque user qui possède des membres."""
    Family = apps.get_model('genealogy', 'Family')
    FamilyMembership = apps.get_model('genealogy', 'FamilyMembership')
    FamilyMember = apps.get_model('genealogy', 'FamilyMember')
    User = apps.get_model('auth', 'User')
    from django.utils.text import slugify

    owner_ids = list(
        FamilyMember.objects.values_list('owner_id', flat=True).distinct()
    )
    for owner_id in owner_ids:
        try:
            user = User.objects.get(id=owner_id)
        except User.DoesNotExist:
            continue

        base = slugify(f"famille-{user.username}")[:200] or f"famille-{user.id}"
        slug = base
        i = 1
        while Family.objects.filter(slug=slug).exists():
            slug = f"{base}-{i}"
            i += 1

        family = Family.objects.create(
            name=f"Famille de {user.username}",
            slug=slug,
            created_by=user,
        )
        FamilyMembership.objects.get_or_create(
            family=family, user=user, defaults={'role': 'owner'},
        )
        FamilyMember.objects.filter(owner_id=owner_id, family__isnull=True).update(family=family)


class Migration(migrations.Migration):

    dependencies = [
        ('genealogy', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Family',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=200, verbose_name='Nom de la famille')),
                ('slug', models.SlugField(max_length=250, unique=True, verbose_name='Slug')),
                ('description', models.TextField(blank=True, null=True, verbose_name='Description')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Créée le')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Modifiée le')),
                ('created_by', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='families_created',
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                'verbose_name': 'Famille',
                'verbose_name_plural': 'Familles',
                'ordering': ['name'],
            },
        ),
        migrations.CreateModel(
            name='FamilyMembership',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('role', models.CharField(choices=[('owner', 'Propriétaire'), ('editor', 'Éditeur'), ('viewer', 'Lecteur')], default='viewer', max_length=20, verbose_name='Rôle')),
                ('joined_at', models.DateTimeField(auto_now_add=True, verbose_name='Rejoint le')),
                ('family', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='memberships', to='genealogy.family')),
                ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='family_memberships', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Adhésion famille',
                'verbose_name_plural': 'Adhésions familles',
                'unique_together': {('family', 'user')},
            },
        ),
        migrations.CreateModel(
            name='FamilyInvite',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('email', models.EmailField(max_length=254, verbose_name='Email invité')),
                ('role', models.CharField(choices=[('owner', 'Propriétaire'), ('editor', 'Éditeur'), ('viewer', 'Lecteur')], default='editor', max_length=20)),
                ('token', models.UUIDField(default=uuid.uuid4, unique=True, verbose_name='Token')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('accepted', models.BooleanField(default=False)),
                ('accepted_at', models.DateTimeField(blank=True, null=True)),
                ('accepted_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='invites_accepted', to=settings.AUTH_USER_MODEL)),
                ('family', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='invites', to='genealogy.family')),
                ('invited_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='invites_sent', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Invitation famille',
                'verbose_name_plural': 'Invitations familles',
            },
        ),
        migrations.AddField(
            model_name='familymember',
            name='family',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='family_members', to='genealogy.family', verbose_name='Famille'),
        ),
        migrations.RunPython(migrate_owners_to_families, migrations.RunPython.noop),
    ]