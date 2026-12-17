from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.analysis import enqueue
from core.models import AnalysisJob, DemoDataset, Project, Researcher


class Command(BaseCommand):
    help = 'Queue AI analysis only for provenance-registered demo accounts/projects.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **opts):
        dataset = DemoDataset.objects.filter(name='researchos-demo-v1').first()
        if not dataset:
            raise CommandError('No registered demo dataset. Run demo_data first.')
        targets = list(Researcher.objects.filter(pk__in=dataset.records.get('core.Researcher',[]))) + list(Project.objects.filter(pk__in=dataset.records.get('core.Project',[])))
        self.stdout.write(f'{len(targets)} registered demo objects; '+('queueing jobs' if opts['apply'] else 'dry run'))
        if opts['apply']:
            with transaction.atomic():
                dataset = DemoDataset.objects.select_for_update().get(pk=dataset.pk)
                for obj in targets:
                    job = enqueue(obj)
                    dataset.records.setdefault('core.AnalysisJob',[]).append(job.pk)
                dataset.save(update_fields=['records'])
