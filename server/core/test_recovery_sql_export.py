from django.test import SimpleTestCase
from scripts.export_recovery_sql import build_installer, local_source


class SQLEditorExportTests(SimpleTestCase):
    def test_local_export_cannot_follow_remote_or_duplicate_host_parameters(self):
        base = 'postgresql://postgres@/postgres?host=/workspace/.academy/pg-rehearsal'
        self.assertEqual(local_source(base)[1], '/workspace/.academy/pg-rehearsal')
        for unsafe in (base+'&hostaddr=127.0.0.1',base+'&host=example.invalid',base+'&host=',base+'&service=anything',base+'&port=6543','postgresql://postgres@example.invalid/postgres'):
            with self.subTest(uri=unsafe), self.assertRaises(ValueError):local_source(unsafe)

    def test_header_settings_are_local_and_multiline_data_is_preserved(self):
        value = "'Fictional research\nSET score = 80\nend'"
        dump = 'SET statement_timeout = 0;\n' + "SELECT pg_catalog.set_config('search_path', '', false);\n" + 'CREATE SCHEMA "researchos_recovery_v1";\n' + f'INSERT INTO "researchos_recovery_v1"."researcher" (bio) VALUES ({value});\n'
        sql = build_installer(dump, 'REVOKE ALL ON SCHEMA researchos_recovery_v1 FROM PUBLIC;')
        self.assertIn('BEGIN;\n', sql)
        self.assertIn('SET LOCAL statement_timeout = 0;', sql)
        self.assertIn("pg_catalog.set_config('search_path', '', true)", sql)
        self.assertIn(value, sql)
        self.assertIn('COMMIT;\nSELECT jsonb_build_object', sql)
        self.assertIn('SET LOCAL default_tablespace', build_installer(dump+'-- Table defaults\nSET default_tablespace = \'\';\n', ''))

    def test_psql_protocol_and_legacy_schema_cannot_enter_the_installer(self):
        base = 'CREATE SCHEMA "researchos_recovery_v1";\n'
        for unsafe in ('\\connect postgres\n', 'COPY researcher FROM stdin;\n', 'DROP TABLE anything;\n', 'CREATE EXTENSION vector;\n', 'INSERT INTO public.researcher VALUES (1);\n', 'INSERT INTO "public"."researcher" VALUES (1);\n'):
            with self.subTest(statement=unsafe), self.assertRaises(ValueError):
                build_installer(base+unsafe, '')

    def test_existing_schema_is_never_silently_adopted(self):
        with self.assertRaises(ValueError):
            build_installer('CREATE SCHEMA IF NOT EXISTS "researchos_recovery_v1";', '')
