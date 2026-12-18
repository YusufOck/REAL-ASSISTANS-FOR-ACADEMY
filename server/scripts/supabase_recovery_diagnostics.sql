-- Comprehensive follow-up: native vector index / triggers / RLS were found.
-- Run the ENTIRE file in Supabase SQL Editor and share the single JSON cell.
-- All application column types, not only the three extra legacy columns.
-- Read-only schema metadata; no application rows or password hashes are selected.
-- Function bodies are deliberately excluded. This is not a full DB backup.
BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '30s';
WITH selected_tables AS (
    SELECT c.oid, n.nspname AS schema_name, c.relname AS table_name,
           c.relrowsecurity AS row_security_enabled,
           c.relforcerowsecurity AS force_row_security,
           pg_catalog.pg_get_userbyid(c.relowner) AS owner
    FROM pg_catalog.pg_class c
    JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
      AND c.relname IN (
          'researcher', 'project', 'project_researcher', 'researcher_skill',
          'notification', 'collaboration_request', 'publication',
          'author_publication', 'department', 'skill', 'entity_tag', 'tag',
          'funding_agency', 'funding_agency_grant',
          'core_analysisjob', 'core_demodataset', 'auth_user',
          'auth_user_groups', 'auth_user_user_permissions', 'django_admin_log'
      )
)
SELECT jsonb_build_object(
    'database', current_database(),
    'postgres_version', current_setting('server_version'),
    'executing_role', (
        SELECT jsonb_build_object('name', current_user, 'session_user', session_user,
            'superuser', rolsuper, 'bypass_rls', rolbypassrls)
        FROM pg_catalog.pg_roles WHERE rolname = current_user
    ),
    'extensions', (
        SELECT jsonb_agg(jsonb_build_object('name', e.extname, 'version', e.extversion, 'schema', n.nspname) ORDER BY e.extname)
        FROM pg_catalog.pg_extension e
        JOIN pg_catalog.pg_namespace n ON n.oid = e.extnamespace
    ),
    'core_migrations', (
        SELECT jsonb_agg(jsonb_build_object('name', name, 'applied', applied) ORDER BY applied, name)
        FROM public.django_migrations WHERE app = 'core'
    ),
    'tables', (
        SELECT jsonb_agg(jsonb_build_object('table', table_name,
            'row_security_enabled', row_security_enabled, 'force_row_security', force_row_security,
            'owner', owner, 'rls_active_for_executing_role', pg_catalog.row_security_active(oid),
            'can_select', has_table_privilege(oid, 'SELECT'),
            'can_insert', has_table_privilege(oid, 'INSERT'),
            'can_update', has_table_privilege(oid, 'UPDATE'),
            'can_delete', has_table_privilege(oid, 'DELETE')) ORDER BY table_name)
        FROM selected_tables
    ),
    'columns', (
        SELECT jsonb_agg(jsonb_build_object(
            'table', t.table_name, 'column', a.attname,
            'type', pg_catalog.format_type(a.atttypid, a.atttypmod),
            'not_null', a.attnotnull,
            'default', pg_catalog.pg_get_expr(d.adbin, d.adrelid),
            'identity', a.attidentity, 'generated', a.attgenerated
        ) ORDER BY t.table_name, a.attnum)
        FROM selected_tables t
        JOIN pg_catalog.pg_attribute a ON a.attrelid = t.oid
        LEFT JOIN pg_catalog.pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
        WHERE a.attnum > 0 AND NOT a.attisdropped
    ),
    'indexes', (
        SELECT jsonb_agg(jsonb_build_object('table', i.tablename, 'name', i.indexname, 'definition', i.indexdef) ORDER BY i.tablename, i.indexname)
        FROM pg_catalog.pg_indexes i
        JOIN selected_tables t ON t.schema_name = i.schemaname AND t.table_name = i.tablename
    ),
    'constraints', (
        SELECT jsonb_agg(jsonb_build_object(
            'schema', n.nspname, 'table', source.relname,
            'name', c.conname, 'type', c.contype,
            'definition', pg_catalog.pg_get_constraintdef(c.oid, true),
            'validated', c.convalidated
        ) ORDER BY n.nspname, source.relname, c.conname)
        FROM pg_catalog.pg_constraint c
        JOIN pg_catalog.pg_class source ON source.oid = c.conrelid
        JOIN pg_catalog.pg_namespace n ON n.oid = source.relnamespace
        WHERE c.conrelid IN (SELECT oid FROM selected_tables)
           OR c.confrelid IN (SELECT oid FROM selected_tables)
    ),
    'triggers', (
        SELECT jsonb_agg(jsonb_build_object('table', t.table_name, 'name', g.tgname,
            'enabled', g.tgenabled, 'definition', pg_catalog.pg_get_triggerdef(g.oid, true),
            'function_schema', fn.nspname, 'function_name', f.proname,
            'function_security_definer', f.prosecdef,
            'function_body_md5', md5(f.prosrc)) ORDER BY t.table_name, g.tgname)
        FROM pg_catalog.pg_trigger g JOIN selected_tables t ON t.oid = g.tgrelid
        JOIN pg_catalog.pg_proc f ON f.oid = g.tgfoid
        JOIN pg_catalog.pg_namespace fn ON fn.oid = f.pronamespace
        WHERE NOT g.tgisinternal
    ),
    'policies', (
        SELECT jsonb_agg(jsonb_build_object('table', p.tablename, 'name', p.policyname,
            'roles', p.roles, 'command', p.cmd, 'permissive', p.permissive,
            'using', p.qual, 'with_check', p.with_check) ORDER BY p.tablename, p.policyname)
        FROM pg_catalog.pg_policies p
        JOIN selected_tables t ON t.schema_name = p.schemaname AND t.table_name = p.tablename
    )
) AS recovery_diagnostics;
COMMIT;
