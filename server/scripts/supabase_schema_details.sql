-- Follow-up to the owner's inventory: investigate historical schema drift.
-- Run the ENTIRE file in Supabase SQL Editor and share the single JSON cell.
-- Focus: the three unmapped columns and indexes/constraints on affected tables.
-- Read-only schema metadata; no application rows or password hashes are selected.
-- This does not change/fake migration history and is not a database backup.
BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '30s';
WITH selected_tables AS (
    SELECT c.oid, n.nspname AS schema_name, c.relname AS table_name,
           c.relrowsecurity AS row_security_enabled
    FROM pg_catalog.pg_class c
    JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
      AND c.relname IN ('researcher', 'project', 'project_researcher')
)
SELECT jsonb_build_object(
    'database', current_database(),
    'postgres_version', current_setting('server_version'),
    'core_migrations', (
        SELECT jsonb_agg(jsonb_build_object('name', name, 'applied', applied) ORDER BY applied, name)
        FROM public.django_migrations WHERE app = 'core'
          AND (name LIKE '0005_%' OR name LIKE '0011_%')
    ),
    'tables', (
        SELECT jsonb_agg(jsonb_build_object('table', table_name, 'row_security_enabled', row_security_enabled) ORDER BY table_name)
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
          AND ((t.table_name = 'project' AND a.attname IN ('budget', 'updated_at'))
            OR (t.table_name = 'researcher' AND a.attname = 'updated_at'))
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
        SELECT jsonb_agg(jsonb_build_object('table', t.table_name, 'name', g.tgname, 'enabled', g.tgenabled) ORDER BY t.table_name, g.tgname)
        FROM pg_catalog.pg_trigger g JOIN selected_tables t ON t.oid = g.tgrelid
        WHERE NOT g.tgisinternal
    )
) AS recovery_schema_details;
COMMIT;
