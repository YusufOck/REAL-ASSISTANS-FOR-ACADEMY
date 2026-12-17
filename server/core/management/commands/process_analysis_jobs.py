import time
from django.core.management.base import BaseCommand
from core.analysis import process_one


class Command(BaseCommand):
    help = 'Process persisted AI jobs. Use --once for a bounded queue drain.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')

    def handle(self, *args, **options):
        while True:
            worked = process_one()
            if not worked:
                if options['once']:
                    return
                time.sleep(2)
