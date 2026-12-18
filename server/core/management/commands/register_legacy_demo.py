"""Register reviewed legacy IDs; never infer that a real-looking user is dummy."""
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Q
from django.contrib.admin.models import LogEntry
from core.models import FundingAgencyGrant, AnalysisJob, AuthorPublication, CollaborationRequest, DemoDataset, EntityTag, Notification, Project, ProjectResearcher, Publication, Researcher, ResearcherSkill
from core.management.commands.demo_data import DELETE_ORDER, NAME, preflight
from core.recovery_schema import assert_cleanup_schema


class Command(BaseCommand):
    help = 'Dry-run registration of explicitly reviewed legacy dummy researcher IDs. Does not delete data.'

    def add_arguments(self, parser):
        scope = parser.add_mutually_exclusive_group(required=True)
        scope.add_argument('--researcher-ids', help='Comma-separated exact IDs reviewed by the owner')
        scope.add_argument('--all-accounts-confirmed', action='store_true', help='Owner has confirmed every existing account is dummy; includes unlinked auth accounts')
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **opts):
        if opts['apply']:
            assert_cleanup_schema(connection, DELETE_ORDER + ['core.DemoDataset'])
        all_accounts = opts['all_accounts_confirmed']
        if all_accounts:
            ids = list(Researcher.objects.values_list('pk', flat=True))
        else:
            try: ids = sorted(set(int(value) for value in opts['researcher_ids'].split(',')))
            except ValueError: raise CommandError('Supply exact numeric researcher IDs.') from None
            if not ids: raise CommandError('At least one reviewed ID is required.')
        with transaction.atomic():
            if DemoDataset.objects.filter(name=NAME).exists():raise CommandError('A registered dataset already exists; refusing to replace its provenance.')
            profiles=Researcher.objects.select_for_update().filter(pk__in=ids)
            if profiles.count()!=len(ids):raise CommandError('Some reviewed IDs do not exist.')
            user_ids = list(User.objects.values_list('pk', flat=True)) if all_accounts else list(profiles.exclude(user=None).values_list('user_id',flat=True))
            if not all_accounts and User.objects.filter(pk__in=user_ids).filter(Q(is_staff=True)|Q(is_superuser=True)).exists():raise CommandError('Refusing to register staff or superuser accounts for deletion.')
            projects=Project.objects.filter(pi_id__in=ids)
            project_ids=list(projects.values_list('pk',flat=True))
            publications=Publication.objects.filter(Q(project_id__in=project_ids)|Q(main_author_id__in=ids)|Q(pk__in=AuthorPublication.objects.filter(researcher_id__in=ids).values('publication_id'))).distinct() if all_accounts else Publication.objects.filter(project_id__in=project_ids).filter(Q(main_author_id__in=ids)|Q(main_author__isnull=True))
            requests=CollaborationRequest.objects.filter(project_id__in=project_ids,sender_id__in=ids,receiver_id__in=ids)
            records={}
            for rows in [profiles,User.objects.filter(pk__in=user_ids),projects,publications,
                ProjectResearcher.objects.filter(project_id__in=project_ids,researcher_id__in=ids),
                ResearcherSkill.objects.filter(researcher_id__in=ids),requests,
                AuthorPublication.objects.filter(publication_id__in=publications.values('pk'),researcher_id__in=ids),
                Notification.objects.filter(recipient_id__in=ids),
                AnalysisJob.objects.filter(Q(researcher_id__in=ids,project__isnull=True)|Q(project_id__in=project_ids,researcher__isnull=True)),
                EntityTag.objects.filter(Q(entity_type='researcher',entity_id__in=ids)|Q(entity_type='project',entity_id__in=project_ids))]:
                records[rows.model._meta.label]=list(rows.values_list('pk',flat=True))
            if all_accounts:
                records['admin.LogEntry'] = list(LogEntry.objects.filter(user_id__in=user_ids).values_list('pk', flat=True))
                records['core.FundingAgencyGrant'] = list(FundingAgencyGrant.objects.filter(project_id__in=project_ids).values_list('pk', flat=True))
            preflight(records)
            if Notification.objects.filter(request_id__in=requests.values('pk')).exclude(recipient_id__in=ids).exists():raise CommandError('Non-demo notifications refer to these requests; manual review required.')
            self.stdout.write(str({name:len(keys) for name,keys in records.items()}))
            if opts['apply']:
                DemoDataset.objects.create(name=NAME,records=records)
                self.stdout.write('Reviewed legacy IDs registered. No records deleted. Next: demo_data --reset with a private backup directory.')
            else:self.stdout.write('Dry run only. No data changed. Use --apply only for IDs you have verified are dummy data.')
