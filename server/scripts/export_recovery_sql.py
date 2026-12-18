"""Export the verified local-only recovery DB as an atomic SQL Editor installer.

Generated SQL contains new demo password hashes and must stay outside Git.
It never exports the legacy public schema or connects to a remote database.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import parse_qs, urlsplit

import psycopg2
import sqlparse

SCHEMA = 'researchos_recovery_v1'
SOURCE_DATABASE = 'academy_sql_export'


def local_source(uri):
    parsed = urlsplit(uri)
    query = parse_qs(parsed.query, keep_blank_values=True)
    expected_socket = '/workspace/.academy/pg-rehearsal'
    if parsed.scheme not in ('postgres', 'postgresql') or parsed.hostname or parsed.password or query.get('host') != [expected_socket] or set(query)-{'host', 'port'} or query.get('port', ['5432']) != ['5432']:
        raise ValueError('Only the isolated local Unix socket is allowed; never pass DATABASE_URL.')
    return parsed, expected_socket


def build_installer(dump, acl):
    # SQL Editor executes SQL, not psql meta commands or COPY input streams.
    if any(line.startswith('\\') or re.match(r'^COPY\s', line) for line in dump.splitlines()):
        raise ValueError('Dump contains psql-only commands; use INSERT output.')
    if f'CREATE SCHEMA "{SCHEMA}";' not in dump:
        raise ValueError('Expected strict CREATE SCHEMA in the local dump.')
    if re.search(r'(?im)^\s*(DROP\s|CREATE EXTENSION\s)', dump) or re.search(r'\bpublic\.|"public"\.', dump):
        raise ValueError('Dump unexpectedly references legacy public objects or destructive DDL.')
    # Rewrite statement heads, never text inside INSERT string literals.
    # pg_dump also emits SET commands after CREATE SCHEMA/table comments.
    prefix = r'((?:(?:--[^\n]*(?:\n|$))|\s)*)'
    statements = []
    for statement in sqlparse.split(dump):
        statement = re.sub(r'^'+prefix+r'SET ', r'\1SET LOCAL ', statement)
        statement = re.sub(r'^'+prefix+r"SELECT pg_catalog\.set_config\('search_path', '', false\);$", r"\1SELECT pg_catalog.set_config('search_path', '', true);", statement)
        statements.append(statement)
    dump = '\n\n'.join(statements) + '\n'
    # An existing schema fails at CREATE, before any inserts or setval calls.
    return (
        '-- Private recovery installer: new schema + fictional demo records only.\n'
        '-- Existing schema is an error. No public data is changed or deleted.\n'
        '-- Contains new password hashes; do not commit or share publicly.\n'
        'BEGIN;\nSET LOCAL lock_timeout = \'10s\';\n' + dump + '\n' + acl + '\nCOMMIT;\n'
        f'''SELECT jsonb_build_object(
            'recovery_installed', true, 'schema', '{SCHEMA}',
            'users', (SELECT count(*) FROM {SCHEMA}.auth_user),
            'staff', (SELECT count(*) FROM {SCHEMA}.auth_user WHERE is_staff OR is_superuser),
            'researchers', (SELECT count(*) FROM {SCHEMA}.researcher),
            'projects', (SELECT count(*) FROM {SCHEMA}.project),
            'completed_ai_jobs', (SELECT count(*) FROM {SCHEMA}.core_analysisjob WHERE status='completed'),
            'public_data_changed', false
        ) AS recovery_install_result;\n'''
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-uri-file', required=True)
    parser.add_argument('--pg-dump', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    uri = Path(args.local_uri_file).read_text().strip()
    parsed, socket = local_source(uri)
    output = Path(args.output).resolve()
    checkout = Path(__file__).resolve().parents[2]
    if output.is_relative_to(checkout):
        raise ValueError('Generated credentials/SQL must remain outside the checkout.')
    conn = psycopg2.connect(uri, dbname=SOURCE_DATABASE, options=f'-c search_path={SCHEMA}')
    try:
        with conn.cursor() as cursor:
            cursor.execute('SET TRANSACTION READ ONLY')
            cursor.execute('SELECT current_schema(), (SELECT count(*) FROM auth_user), (SELECT count(*) FROM researcher), (SELECT count(*) FROM project)')
            if cursor.fetchone() != (SCHEMA, 4, 4, 1):
                raise ValueError('Local source is not the expected verified new demo dataset.')
            cursor.execute("SELECT count(*) FROM auth_user WHERE password NOT LIKE 'pbkdf2_sha256$%%'")
            if cursor.fetchone()[0]:raise ValueError('Production password hashes are required.')
            cursor.execute("SELECT count(*) FROM core_analysisjob WHERE status != 'completed'")
            if cursor.fetchone()[0]:raise ValueError('Finish or review local AI jobs before exporting.')
            cursor.execute('SELECT count(*) FROM core_analysisjob')
            if cursor.fetchone()[0] != 5:raise ValueError('Expected five verified AI jobs.')
            cursor.execute('SELECT count(*) FROM django_session')
            if cursor.fetchone()[0]:raise ValueError('Do not export local browser sessions.')
            cursor.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p')")
            if cursor.fetchone()[0]:raise ValueError('The export source must have no legacy public tables.')
        conn.rollback()
    finally:
        conn.close()
    dump = subprocess.run([
        args.pg_dump, '--host', socket, '--username', parsed.username or 'postgres',
        '--dbname', SOURCE_DATABASE, '--schema', SCHEMA, '--no-owner', '--no-acl',
        '--quote-all-identifiers', '--inserts', '--column-inserts', '--rows-per-insert=100',
    ], check=True, capture_output=True, text=True).stdout
    prep = (Path(__file__).parent/'supabase_prepare_recovery_schema.sql').read_text()
    acl = 'REVOKE ALL ON SCHEMA' + prep.split('REVOKE ALL ON SCHEMA', 1)[1].rstrip().removesuffix('COMMIT;')
    installer = build_installer(dump, acl)
    output.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as stream:
        stream.write(installer)
        stream.flush()
        os.fsync(stream.fileno())
    print(f'Private SQL Editor installer saved ({len(installer.encode())} bytes). No remote database contacted.')


if __name__ == '__main__':
    main()
