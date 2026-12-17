-- Run only in your Supabase project's SQL Editor. Read-only, no credentials.
BEGIN TRANSACTION READ ONLY;
SELECT current_database(), current_schema(), current_user;
SELECT app, name, applied FROM django_migrations WHERE app = 'core' ORDER BY applied;
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name IN
('researcher','project','project_researcher','researcher_skill','notification','collaboration_request')
ORDER BY table_name, ordinal_position;
SELECT 'researcher' AS entity, count(*) FROM researcher
UNION ALL SELECT 'project', count(*) FROM project
UNION ALL SELECT 'auth_user', count(*) FROM auth_user;
-- Inspect these privately to identify exact test records; names alone are not proof.
SELECT researcher_id, full_name, email, user_id, created_at FROM researcher ORDER BY researcher_id;
SELECT project_id, title, pi_id FROM project ORDER BY project_id;
COMMIT;
