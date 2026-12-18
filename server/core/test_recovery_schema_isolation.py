"""A clean application namespace must not read or modify legacy public data."""
import copy
import json
from io import StringIO
from pathlib import Path
import tempfile
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.backends import TokenBackend
from rest_framework_simplejwt.tokens import RefreshToken

from core.models import Project, Researcher
from research_backend.database_schema import recovery_schema_options, recovery_token_issuer


class SchemaSelectionTests(SimpleTestCase):
    def test_namespace_never_has_a_public_fallback(self):
        self.assertEqual(recovery_schema_options(''), {})
        self.assertEqual(recovery_schema_options('researchos_recovery_v1'), {'options':'-c search_path=researchos_recovery_v1'})
        self.assertIsNone(recovery_token_issuer(''))
        self.assertEqual(recovery_token_issuer('researchos_recovery_v1'),'researchos:researchos_recovery_v1')
        for unsafe in ('public', 'auth', 'researchos_recovery_v1,public', 'researchos_recovery_x -c role=postgres', 'researchos_recovery_x;DROP SCHEMA public'):
            with self.assertRaises(ImproperlyConfigured):recovery_schema_options(unsafe)


@skipUnless(connection.vendor == 'postgresql', 'Requires isolated PostgreSQL')
class RecoverySchemaIsolationTests(TransactionTestCase):
    def test_fresh_migrations_admin_login_and_no_public_fallback_preserve_legacy(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            if not cursor.fetchone():self.skipTest('pgvector must be available on the isolated test server')
            cursor.execute('CREATE EXTENSION IF NOT EXISTS vector')
        legacy_user=User.objects.create_superuser(username='legacy-owner',password='Legacy-fixture-94!')
        old_refresh=RefreshToken.for_user(legacy_user)
        old_access=str(old_refresh.access_token)
        old_refresh=str(old_refresh)
        legacy=Researcher.objects.create(user=legacy_user,full_name='Legacy fixture',email='legacy@example.invalid')
        project=Project.objects.create(title='Legacy project',pi=legacy)
        legacy_names=['0005_projectresearcher_contribution_pct_and_more','0011_project_budget_researcher_idx_researcher_name_and_more']
        for name in legacy_names:MigrationRecorder(connection).record_applied('core',name)
        original_options=copy.deepcopy(connection.settings_dict.get('OPTIONS', {}))
        schema='researchos_recovery_v1'
        with connection.cursor() as cursor:
            cursor.execute('ALTER TABLE public.researcher ADD COLUMN updated_at timestamptz DEFAULT now()')
            cursor.execute('ALTER TABLE public.project ADD COLUMN budget numeric(18,2)')
            cursor.execute('ALTER TABLE public.researcher ALTER COLUMN embedding TYPE vector(768) USING NULL::vector(768)')
            cursor.execute('UPDATE public.researcher SET embedding=%s WHERE researcher_id=%s', ['['+','.join(['1']*768)+']',legacy.pk])
            cursor.execute('UPDATE public.project SET budget=1234567890123456.78 WHERE project_id=%s', [project.pk])
            cursor.execute('CREATE INDEX recovery_legacy_vector ON public.researcher USING hnsw (embedding vector_cosine_ops)')
            cursor.execute('CREATE TABLE public.legacy_only_fixture (id integer PRIMARY KEY)')
            cursor.execute('INSERT INTO public.legacy_only_fixture VALUES (1)')
            cursor.execute('ALTER TABLE public.researcher ENABLE ROW LEVEL SECURITY')
            cursor.execute('CREATE POLICY recovery_legacy_read ON public.researcher FOR SELECT USING (true)')
            cursor.execute('CREATE FUNCTION public.recovery_legacy_modtime() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN NEW.updated_at=now(); RETURN NEW; END $$')
            cursor.execute('CREATE TRIGGER recovery_legacy_modtime BEFORE UPDATE ON public.researcher FOR EACH ROW EXECUTE FUNCTION public.recovery_legacy_modtime()')
            cursor.execute('SELECT embedding::text,updated_at FROM public.researcher WHERE researcher_id=%s',[legacy.pk])
            original_legacy=cursor.fetchone()
        try:
            with self.assertRaisesMessage(CommandError,'unknown core migration history'):
                call_command('check_recovery_schema',stdout=StringIO())
            with connection.cursor() as cursor:
                cursor.execute((settings.BASE_DIR/'scripts'/'supabase_prepare_recovery_schema.sql').read_text())
            connection.close()
            connection.settings_dict['OPTIONS']={**original_options,**recovery_schema_options(schema)}
            backend=TokenBackend(algorithm='HS256',signing_key=settings.SECRET_KEY,issuer=recovery_token_issuer(schema))
            with override_settings(DATABASE_SCHEMA=schema), patch('rest_framework_simplejwt.state.token_backend',backend), tempfile.TemporaryDirectory() as folder:
                # The connection startup option is used, not a one-off SET on
                # a session that a pooler could return to a different schema.
                with connection.cursor() as cursor:
                    cursor.execute('SELECT current_schema(),current_schemas(false),to_regclass(%s)', ['legacy_only_fixture'])
                    self.assertEqual(cursor.fetchone(),(schema,[schema],None))
                call_command('migrate',interactive=False,verbosity=0,stdout=StringIO())
                output=StringIO()
                call_command('check_recovery_schema',stdout=output)
                self.assertIn('gate passed',output.getvalue())
                credentials=Path(folder)/'accounts.json'
                call_command('demo_data',apply=True,with_admin=True,credentials_file=str(credentials),stdout=StringIO())
                accounts=json.loads(credentials.read_text())['accounts']
                self.assertEqual(len(accounts),4)
                self.assertEqual(User.objects.count(),4)
                owner=next(row for row in accounts if row['is_staff'])
                self.assertTrue(User.objects.get(username=owner['email']).is_superuser)
                client=APIClient()
                client.credentials(HTTP_AUTHORIZATION='Bearer '+old_access)
                self.assertEqual(client.get('/api/researchers/me/').status_code,401)
                self.assertEqual(client.post('/api/token/refresh/',{'refresh':old_refresh},format='json').status_code,401)
                client.credentials()
                tokens=client.post('/api/token/',{'username':owner['email'],'password':owner['password']},format='json')
                self.assertEqual(tokens.status_code,200)
                client.credentials(HTTP_AUTHORIZATION='Bearer '+tokens.data['access'])
                self.assertEqual(client.get('/api/researchers/me/').status_code,200)
                self.assertTrue(client.login(username=owner['email'],password=owner['password']))
                self.assertEqual(client.get('/admin/').status_code,200)
                with connection.cursor() as cursor:
                    cursor.execute('SELECT embedding::text,updated_at FROM public.researcher WHERE researcher_id=%s',[legacy.pk])
                    self.assertEqual(cursor.fetchone(),original_legacy)
                    cursor.execute('SELECT budget::text FROM public.project WHERE project_id=%s',[project.pk])
                    self.assertEqual(cursor.fetchone()[0],'1234567890123456.78')
                    cursor.execute('SELECT count(*) FROM public.auth_user')
                    self.assertEqual(cursor.fetchone()[0],1)
                    cursor.execute("SELECT EXISTS (SELECT 1 FROM pg_namespace n CROSS JOIN LATERAL aclexplode(n.nspacl) a WHERE n.nspname=%s AND a.grantee=0 AND a.privilege_type='USAGE')",[schema])
                    self.assertFalse(cursor.fetchone()[0])
                    cursor.execute('SELECT count(*) FROM django_migrations WHERE app=%s AND name IN (%s,%s)',['core',*legacy_names])
                    self.assertEqual(cursor.fetchone()[0],0)
                    cursor.execute('SELECT count(*) FROM public.django_migrations WHERE app=%s AND name IN (%s,%s)',['core',*legacy_names])
                    self.assertEqual(cursor.fetchone()[0],2)
                    cursor.execute('SELECT count(*) FROM pg_trigger WHERE tgname=%s',['recovery_legacy_modtime'])
                    self.assertEqual(cursor.fetchone()[0],1)
                # An incorrect namespace setting must fail closed.
                with override_settings(DATABASE_SCHEMA='researchos_recovery_wrong'):
                    with self.assertRaisesMessage(CommandError,'does not match DATABASE_SCHEMA'):
                        call_command('check_recovery_schema',stdout=StringIO())
        finally:
            connection.close()
            connection.settings_dict['OPTIONS']=original_options
            with connection.cursor() as cursor:
                cursor.execute('DROP SCHEMA IF EXISTS researchos_recovery_v1 CASCADE')
                cursor.execute('DROP TRIGGER IF EXISTS recovery_legacy_modtime ON public.researcher')
                cursor.execute('DROP FUNCTION IF EXISTS public.recovery_legacy_modtime()')
                cursor.execute('DROP POLICY IF EXISTS recovery_legacy_read ON public.researcher')
                cursor.execute('ALTER TABLE public.researcher DISABLE ROW LEVEL SECURITY')
                cursor.execute('DROP INDEX IF EXISTS public.recovery_legacy_vector')
                cursor.execute('ALTER TABLE public.researcher ALTER COLUMN embedding TYPE jsonb USING embedding::text::jsonb')
                cursor.execute('ALTER TABLE public.researcher DROP COLUMN updated_at')
                cursor.execute('ALTER TABLE public.project DROP COLUMN budget')
                cursor.execute('DROP TABLE IF EXISTS public.legacy_only_fixture')
            for name in legacy_names:MigrationRecorder(connection).record_unapplied('core',name)
