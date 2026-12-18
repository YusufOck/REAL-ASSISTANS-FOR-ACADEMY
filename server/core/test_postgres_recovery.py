"""PostgreSQL-specific recovery checks; always use an isolated test database."""
from io import StringIO
from pathlib import Path
import tempfile
from unittest import skipUnless

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase, TransactionTestCase

from core.models import Researcher


@skipUnless(connection.vendor == 'postgresql', 'Requires isolated PostgreSQL')
class ExternalDatabaseReferenceTests(TestCase):
    def test_external_cascade_cannot_escape_the_backup_plan(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            call_command('demo_data', apply=True, credentials_file=str(path/'original.json'), stdout=StringIO())
            researcher = Researcher.objects.first()
            with connection.cursor() as cursor:
                cursor.execute('CREATE TABLE recovery_external_fixture (id integer PRIMARY KEY, researcher_id integer REFERENCES researcher(researcher_id) ON DELETE CASCADE)')
                try:
                    cursor.execute('INSERT INTO recovery_external_fixture VALUES (1, %s)', [researcher.pk])
                    with self.assertRaisesMessage(CommandError, 'outside the backup plan'):
                        call_command('demo_data', apply=True, reset=True, credentials_file=str(path/'replacement.json'), backup_dir=str(path/'backup'), stdout=StringIO())
                    cursor.execute('SELECT count(*) FROM recovery_external_fixture')
                    self.assertEqual(cursor.fetchone()[0], 1)
                    self.assertTrue(Researcher.objects.filter(pk=researcher.pk).exists())
                    self.assertFalse((path/'replacement.json').exists())
                finally:
                    cursor.execute('DROP TABLE recovery_external_fixture')


@skipUnless(connection.vendor == 'postgresql', 'Requires isolated PostgreSQL')
class SchemaDetailsSQLTests(TransactionTestCase):
    def test_cli_gate_uses_a_read_only_postgres_transaction(self):
        from django.test.utils import CaptureQueriesContext
        output = StringIO()
        with CaptureQueriesContext(connection) as queries:
            call_command('check_recovery_schema', stdout=output)
        self.assertIn('gate passed', output.getvalue())
        statements = [item['sql'].lstrip().upper() for item in queries]
        self.assertIn('SET TRANSACTION READ ONLY', statements)
        self.assertFalse(any(sql.startswith(('INSERT ', 'UPDATE ', 'DELETE ', 'ALTER ', 'DROP ', 'CREATE ')) for sql in statements))

    def test_followup_query_reports_exact_types_in_a_read_only_transaction(self):
        script = (settings.BASE_DIR/'scripts'/'supabase_schema_details.sql').read_text()
        # Leave the query's explicit transaction open long enough to inspect it.
        self.assertTrue(script.rstrip().endswith('COMMIT;'))
        query = script.rstrip().removesuffix('COMMIT;')
        with connection.cursor() as cursor:
            try:
                # Synthetic drift to exercise the metadata query, not a claim
                # about the real live types (which the owner has yet to supply).
                cursor.execute('ALTER TABLE project ADD COLUMN budget numeric(12,2), ADD COLUMN updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP')
                cursor.execute('ALTER TABLE researcher ADD COLUMN updated_at timestamptz')
                cursor.execute(query)
                report = cursor.fetchone()[0]
                if isinstance(report, str):
                    import json
                    report = json.loads(report)
                columns = {(col['table'], col['column']): col for col in report['columns']}
                self.assertEqual(len(columns), 3)
                self.assertEqual(columns['project', 'budget']['type'], 'numeric(12,2)')
                self.assertTrue(columns['project', 'updated_at']['not_null'])
                self.assertFalse(columns['researcher', 'updated_at']['not_null'])
                self.assertTrue(report['indexes'])
                self.assertTrue(report['constraints'])
                cursor.execute('SHOW transaction_read_only')
                self.assertEqual(cursor.fetchone()[0], 'on')
            finally:
                cursor.execute('ROLLBACK')
                cursor.execute('ALTER TABLE project DROP COLUMN IF EXISTS budget, DROP COLUMN IF EXISTS updated_at')
                cursor.execute('ALTER TABLE researcher DROP COLUMN IF EXISTS updated_at')
