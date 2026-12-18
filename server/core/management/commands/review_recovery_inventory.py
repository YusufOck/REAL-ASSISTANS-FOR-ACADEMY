import json
import os
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from core.recovery_review import review_inventory


class Command(BaseCommand):
    requires_system_checks = []
    help = 'Review the SQL Editor inventory offline against this checkout. Never connects to a database.'

    def add_arguments(self, parser):
        parser.add_argument('--input', required=True)
        parser.add_argument('--output')

    def handle(self, *args, **opts):
        try:
            report = review_inventory(json.loads(Path(opts['input']).read_text()))
        except (OSError, ValueError, TypeError):
            raise CommandError('Cannot read inventory. Supply the JSON result of supabase_inventory.sql; do not supply credentials.') from None
        encoded = json.dumps(report, indent=2)
        if opts['output']:
            path = Path(opts['output'])
            repo = Path(__file__).resolve().parents[4]
            if path.resolve().is_relative_to(repo):
                raise CommandError('Keep inventory reports outside the checkout.')
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, 'w') as stream:
                stream.write(encoded)
        self.stdout.write(encoded)
        if not report['review_passed']:
            raise CommandError('Inventory review found blockers; database remains unchanged.')
