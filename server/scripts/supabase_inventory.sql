-- Supabase SQL Editor: run this read-only inventory and share the single JSON result.
-- It contains schema/counts only; account passwords and API keys are not selected.
BEGIN TRANSACTION READ ONLY;
SELECT jsonb_build_object(
    'database', current_database(),
    'counts', jsonb_build_object(
        'users', (SELECT count(*) FROM public.auth_user),
        'staff', (SELECT count(*) FROM public.auth_user WHERE is_staff OR is_superuser),
        'researchers', (SELECT count(*) FROM public.researcher),
        'unlinked_users', (SELECT count(*) FROM public.auth_user u WHERE NOT EXISTS (SELECT 1 FROM public.researcher r WHERE r.user_id = u.id)),
        'projects', (SELECT count(*) FROM public.project)
    ),
    'core_migrations', (SELECT jsonb_agg(name ORDER BY name) FROM public.django_migrations WHERE app = 'core'),
    'columns', (
        SELECT jsonb_object_agg(table_name, columns)
        FROM (
            SELECT table_name, jsonb_agg(column_name ORDER BY ordinal_position) AS columns
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name IN
                ('researcher','project','project_researcher','researcher_skill','notification','collaboration_request','core_analysisjob','core_demodataset')
            GROUP BY table_name
        ) grouped_columns
    )
) AS recovery_inventory;
COMMIT;
