-- Run only when the reviewed recovery code and its operator are ready.
-- Creates an EMPTY private namespace. Does not migrate, seed, delete or alter
-- public tables, extensions, policies, triggers or migration history.
-- An existing namespace is an error; this script never overwrites it.
BEGIN;
CREATE SCHEMA researchos_recovery_v1 AUTHORIZATION CURRENT_USER;
REVOKE ALL ON SCHEMA researchos_recovery_v1 FROM PUBLIC;
DO $isolation$
DECLARE api_role text;
BEGIN
    FOREACH api_role IN ARRAY ARRAY['anon', 'authenticated', 'service_role']
    LOOP
        IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = api_role) THEN
            EXECUTE format('REVOKE ALL ON SCHEMA researchos_recovery_v1 FROM %I', api_role);
        END IF;
    END LOOP;
END
$isolation$;
COMMIT;
