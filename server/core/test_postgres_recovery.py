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
    def test_native_vector_is_preserved_and_cannot_be_backed_up_as_json(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            if not cursor.fetchone():
                self.skipTest('pgvector must be available on the isolated test server')
            cursor.execute('CREATE EXTENSION IF NOT EXISTS vector')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            call_command('demo_data', apply=True, credentials_file=str(path/'original.json'), stdout=StringIO())
            researcher = Researcher.objects.first()
            with connection.cursor() as cursor:
                cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
                cursor.execute('ALTER TABLE researcher ALTER COLUMN embedding TYPE vector(3) USING NULL::vector(3)')
                try:
                    cursor.execute("UPDATE researcher SET embedding = '[1,2,3]' WHERE researcher_id = %s", [researcher.pk])
                    cursor.execute('CREATE INDEX recovery_vector_fixture ON researcher USING hnsw (embedding vector_cosine_ops)')
                    with self.assertRaisesMessage(CommandError, 'incompatible PostgreSQL type for researcher.embedding'):
                        call_command('demo_data', apply=True, reset=True, credentials_file=str(path/'replacement.json'), backup_dir=str(path/'backup'), stdout=StringIO())
                    cursor.execute('SELECT embedding::text FROM researcher WHERE researcher_id = %s', [researcher.pk])
                    self.assertEqual(cursor.fetchone()[0], '[1,2,3]')
                    self.assertFalse((path/'replacement.json').exists())
                    self.assertFalse((path/'backup').exists())
                finally:
                    cursor.execute('DROP INDEX IF EXISTS recovery_vector_fixture')
                    cursor.execute('ALTER TABLE researcher ALTER COLUMN embedding TYPE jsonb USING embedding::text::jsonb')

    def test_effective_rls_cannot_hide_legacy_rows_from_the_recovery_plan(self):
        from core.management.commands.demo_data import DELETE_ORDER
        from core.recovery_schema import assert_cleanup_schema
        from uuid import uuid4
        role = connection.ops.quote_name('recovery_rls_' + uuid4().hex[:12])
        with connection.cursor() as cursor:
            cursor.execute('SELECT rolcreaterole OR rolsuper FROM pg_roles WHERE rolname = current_user')
            if not cursor.fetchone()[0]:
                self.skipTest('The isolated test role needs permission to create a disposable test role')
            # TestCase rolls back role/grants/RLS at the end of the test.
            cursor.execute(f'CREATE ROLE {role} NOLOGIN')
            cursor.execute(f'GRANT SELECT ON ALL TABLES IN SCHEMA public TO {role}')
            cursor.execute('ALTER TABLE researcher ENABLE ROW LEVEL SECURITY')
            cursor.execute(f'SET LOCAL ROLE {role}')
            try:
                with self.assertRaisesMessage(CommandError, 'row-level security restricts this database role'):
                    assert_cleanup_schema(connection, DELETE_ORDER + ['core.DemoDataset'])
            finally:
                cursor.execute('RESET ROLE')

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
    def test_comprehensive_query_includes_types_policies_and_trigger_identity(self):
        import json
        script = (settings.BASE_DIR/'scripts'/'supabase_recovery_diagnostics.sql').read_text()
        query = script.rstrip().removesuffix('COMMIT;')
        with connection.cursor() as cursor:
            try:
                cursor.execute('ALTER TABLE researcher ENABLE ROW LEVEL SECURITY')
                cursor.execute('CREATE POLICY recovery_policy_fixture ON researcher FOR SELECT USING (false)')
                cursor.execute('CREATE FUNCTION recovery_trigger_fixture() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RETURN NEW; END $$')
                cursor.execute('CREATE TRIGGER recovery_trigger_fixture BEFORE UPDATE ON researcher FOR EACH ROW EXECUTE FUNCTION recovery_trigger_fixture()')
                cursor.execute(query)
                report = cursor.fetchone()[0]
                if isinstance(report, str):report = json.loads(report)
                columns = {(col['table'], col['column']): col for col in report['columns']}
                self.assertEqual(columns['researcher', 'embedding']['type'], 'jsonb')
                self.assertIn(('auth_user', 'password'), columns)  # Definition only, no stored hash.
                self.assertTrue(any(row['name']=='recovery_policy_fixture' for row in report['policies']))
                trigger = next(row for row in report['triggers'] if row['name']=='recovery_trigger_fixture')
                self.assertEqual(trigger['function_name'], 'recovery_trigger_fixture')
                self.assertNotIn('RETURN NEW', json.dumps(report))
                self.assertEqual(len(trigger['function_body_md5']), 32)
                self.assertTrue(next(row for row in report['tables'] if row['table']=='researcher')['row_security_enabled'])
                self.assertIn('bypass_rls', report['executing_role'])
                cursor.execute('SHOW transaction_read_only')
                self.assertEqual(cursor.fetchone()[0], 'on')
            finally:
                cursor.execute('ROLLBACK')
                cursor.execute('DROP TRIGGER IF EXISTS recovery_trigger_fixture ON researcher')
                cursor.execute('DROP FUNCTION IF EXISTS recovery_trigger_fixture()')
                cursor.execute('DROP POLICY IF EXISTS recovery_policy_fixture ON researcher')
                cursor.execute('ALTER TABLE researcher DISABLE ROW LEVEL SECURITY')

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
