"""Manage only explicitly registered demo records, never guessed legacy data."""
import hashlib
import json
import os
import secrets
from pathlib import Path
from django.apps import apps
from django.contrib.auth.models import User
from django.core import serializers
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone
from core.models import DemoDataset, Department, Project, ProjectResearcher, Researcher, ResearcherSkill, Skill
from core.recovery_schema import assert_cleanup_schema

NAME = 'researchos-demo-v1'
DELETE_ORDER = ['admin.LogEntry', 'core.DirectMessage', 'core.AnalysisJob', 'core.Notification', 'core.CollaborationRequest', 'core.AuthorPublication', 'core.Publication', 'core.FundingAgencyGrant', 'core.ProjectResearcher', 'core.Project', 'core.ResearcherSkill', 'core.EntityTag', 'core.Researcher', 'auth.User', 'core.Department', 'core.Skill', 'core.Tag', 'core.FundingAgency']


def preflight(records):
    """Block deletion when a non-demo record refers to a registered demo object."""
    for model in apps.get_models():
        for field in model._meta.fields:
            if not field.is_relation or not field.related_model:
                continue
            ids = records.get(field.related_model._meta.label, [])
            if not ids:
                continue
            outside = model.objects.filter(**{field.attname+'__in': ids}).exclude(pk__in=records.get(model._meta.label, []))
            if outside.exists():
                raise CommandError(f'Refusing cleanup: non-demo {model._meta.label} references demo data.')
    from core.models import EntityTag
    from django.db.models import Q
    if EntityTag.objects.filter(Q(entity_type='researcher', entity_id__in=records.get('core.Researcher', [])) | Q(entity_type='project', entity_id__in=records.get('core.Project', []))).exclude(pk__in=records.get('core.EntityTag', [])).exists():
        raise CommandError('Refusing cleanup: unregistered researcher tags exist.')


class Command(BaseCommand):
    help = 'Inventory or create registered demo data. Defaults to dry run. Never deletes unknown legacy records.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--reset', action='store_true')
        parser.add_argument('--with-admin', action='store_true', help='Include a new demo owner on initial creation; random credentials are stored privately.')
        parser.add_argument('--backup-dir')
        parser.add_argument('--credentials-file')

    def handle(self, *args, **opts):
        counts = {name: apps.get_model(name).objects.count() for name in ('auth.User','core.Researcher','core.Project','core.DemoDataset')}
        self.stdout.write(json.dumps({'counts': counts, 'database_vendor': connection.vendor, 'mode': 'apply' if opts['apply'] else 'dry-run'}))
        if not opts['apply']:
            return
        assert_cleanup_schema(connection, DELETE_ORDER + ['core.DemoDataset'])
        credentials_path = Path(opts['credentials_file']) if opts['credentials_file'] else None
        if not credentials_path:
            raise CommandError('--credentials-file is required; credentials must be stored outside the repository.')
        repo = Path(__file__).resolve().parents[4]
        if credentials_path.resolve().is_relative_to(repo):
            raise CommandError('Credentials must be outside the repository.')
        existing = DemoDataset.objects.filter(name=NAME).first()
        if existing and not opts['reset']:
            self.stdout.write('Registered demo dataset already exists; no changes made.')
            return
        if credentials_path.exists():
            raise CommandError('Credentials file already exists; choose a new path to preserve it.')
        credentials_path.parent.mkdir(parents=True, exist_ok=True)
        include_admin = opts['with_admin']
        credentials=[]
        records={}
        def remember(obj):
            records.setdefault(obj._meta.label, []).append(obj.pk)
            return obj
        # Open the credential file exclusively before any destructive operation.
        fd=os.open(credentials_path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
        try:
            with os.fdopen(fd, 'w') as credential_file, transaction.atomic():
                if connection.vendor == 'postgresql':
                    # Serialize cleanup with concurrent writes, including FK inserts.
                    tables = [apps.get_model(name)._meta.db_table for name in DELETE_ORDER] + [DemoDataset._meta.db_table]
                    connection.cursor().execute('LOCK TABLE ' + ', '.join(connection.ops.quote_name(t) for t in tables) + ' IN SHARE ROW EXCLUSIVE MODE')
                    assert_cleanup_schema(connection, DELETE_ORDER + ['core.DemoDataset'])
                existing=DemoDataset.objects.select_for_update().filter(name=NAME).first()
                if existing:
                    if not opts['backup_dir']:
                        raise CommandError('--backup-dir is required before resetting a registered demo dataset.')
                    # These rows are owned directly by explicitly registered demo
                    # profiles; profile edits and AI jobs may have replaced their IDs.
                    from django.db.models import Q
                    from core.models import AnalysisJob, EntityTag, Notification
                    include_admin = include_admin or User.objects.filter(pk__in=existing.records.get('auth.User', [])).filter(Q(is_staff=True) | Q(is_superuser=True)).exists()
                    roots = existing.records.get('core.Researcher', [])
                    projects = existing.records.get('core.Project', [])
                    existing.records['core.ResearcherSkill'] = list(ResearcherSkill.objects.filter(researcher_id__in=roots).values_list('pk',flat=True))
                    existing.records['core.AnalysisJob'] = list(AnalysisJob.objects.filter(Q(researcher_id__in=roots, project__isnull=True) | Q(project_id__in=projects, researcher__isnull=True)).values_list('pk',flat=True))
                    existing.records['core.EntityTag'] = list(EntityTag.objects.filter(Q(entity_type='researcher',entity_id__in=roots) | Q(entity_type='project',entity_id__in=projects)).values_list('pk',flat=True))
                    existing.records['core.Notification'] = list(Notification.objects.filter(recipient_id__in=roots).values_list('pk',flat=True))
                    preflight(existing.records)
                    backup_dir=Path(opts['backup_dir'])
                    if backup_dir.resolve().is_relative_to(repo):
                        raise CommandError('Backups must be outside the repository.')
                    backup_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
                    objects=[existing]
                    for label, ids in existing.records.items():objects.extend(apps.get_model(label).objects.filter(pk__in=ids))
                    payload=serializers.serialize('json', objects)
                    # Read back and verify a restorable fixture before deleting anything.
                    restored=list(serializers.deserialize('json',payload))
                    if len(restored)!=len(objects):raise CommandError('Backup validation failed.')
                    backup=backup_dir/f'demo-{timezone.now().strftime("%Y%m%dT%H%M%S%f")}.json'
                    backup_fd = os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                    with os.fdopen(backup_fd, 'w') as out:
                        out.write(payload)
                        out.flush()
                        os.fsync(out.fileno())
                    if hashlib.sha256(backup.read_bytes()).hexdigest()!=hashlib.sha256(payload.encode()).hexdigest():raise CommandError('Backup checksum verification failed.')
                    for label in DELETE_ORDER:
                        apps.get_model(label).objects.filter(pk__in=existing.records.get(label, [])).delete()
                    existing.delete()
                    self.stdout.write('Verified demo backup: '+str(backup))
                departments=[remember(Department.objects.create(name='Demo Robotics',code='DEMO-ROB')),remember(Department.objects.create(name='Demo Environmental Science',code='DEMO-ENV'))]
                profiles=[('lead','Demo Project Lead','academician',{'Python':90,'Robotics':85}),('researcher','Demo Researcher','student',{'Python':35,'Machine Learning':80}),('partner','Demo Environmental Partner','academician',{'Python':85,'Remote Sensing':90})]
                if include_admin:
                    profiles.append(('owner', 'Recovery Administrator', 'academician', {}))
                researchers=[]
                for i,(slug,full_name,role,scores) in enumerate(profiles):
                    email=f'demo.{slug}@researchos.example'
                    if User.objects.filter(username=email).exists() or Researcher.objects.filter(email=email).exists():raise CommandError('Demo identity collision with unregistered records; refusing overwrite.')
                    password=secrets.token_urlsafe(24)
                    create_user = User.objects.create_superuser if slug == 'owner' else User.objects.create_user
                    user=remember(create_user(username=email,email=email,password=password))
                    researcher=remember(Researcher.objects.create(user=user,full_name=full_name,email=email,role=role,department=departments[1 if i==2 else 0],bio='Fictional demo researcher using ' + ', '.join(scores) + ' for academic research and environmental monitoring.',skills=scores))
                    researchers.append(researcher)
                    for skill_name,score in scores.items():
                        skill,created=Skill.objects.get_or_create(name=skill_name)
                        if created:remember(skill)
                        remember(ResearcherSkill.objects.create(researcher=researcher,skill=skill,level=score))
                    credentials.append({'email':email,'password':password,'role':role,'is_staff':user.is_staff})
                project=remember(Project.objects.create(title='Demo: Wildfire Monitoring',summary='Demonstration of interdisciplinary academic collaboration.',requirements='Python, Robotics, Remote Sensing',pi=researchers[0],department=departments[0],phase='PLANNING'))
                remember(ProjectResearcher.objects.create(project=project,researcher=researchers[1],role='Researcher',joined_at=timezone.now().date()))
                DemoDataset.objects.create(name=NAME,records=records)
                credential_file.write(json.dumps({'dataset':NAME,'accounts':credentials,'note':'Demo accounts only. No fabricated AI embeddings are generated.'},indent=2))
                credential_file.flush();os.fsync(credential_file.fileno())
        except Exception:
            credentials_path.unlink(missing_ok=True)
            raise
        self.stdout.write('Demo data created. Credentials saved privately to '+str(credentials_path))
