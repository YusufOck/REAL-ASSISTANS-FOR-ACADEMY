from django.core.management.base import BaseCommand
from django.db import connection, transaction
from core.management.commands.demo_data import DELETE_ORDER
from core.recovery_schema import assert_cleanup_schema


class Command(BaseCommand):
    requires_system_checks = []
    help = 'Read-only recovery gate for migration history, columns/types, effective RLS and external foreign keys.'

    def handle(self, *args, **opts):
        with transaction.atomic():
            if connection.vendor == 'postgresql':
                with connection.cursor() as cursor:
                    cursor.execute('SET TRANSACTION READ ONLY')
            assert_cleanup_schema(connection, DELETE_ORDER + ['core.DemoDataset'])
        self.stdout.write('Recovery schema gate passed. Full backup, types/constraints review and staging rehearsal are still required.')
