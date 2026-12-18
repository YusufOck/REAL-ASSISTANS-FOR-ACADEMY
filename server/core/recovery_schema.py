"""Read-only gates for data that Django fixtures cannot safely back up."""
from django.apps import apps
from django.core.management.base import CommandError
from django.db.migrations.loader import MigrationLoader


def assert_cleanup_schema(connection, labels):
    """Never delete data hidden from the ORM's backup or migration history.

    This is a minimum guard, not a substitute for a full PostgreSQL backup and
    staging rehearsal. In particular it does not prove column type compatibility.
    """
    loader = MigrationLoader(connection)
    applied = {name for app, name in loader.applied_migrations if app == 'core'}
    known = {name for app, name in loader.disk_migrations if app == 'core'}
    unknown = sorted(applied - known)
    if unknown:
        raise CommandError('Refusing recovery writes: unknown core migration history: ' + ', '.join(unknown))
    loader.check_consistent_history(connection)
    required = {name for leaf in loader.graph.leaf_nodes('core') for app, name in loader.graph.forwards_plan(leaf) if app == 'core'}
    if required - applied:
        raise CommandError('Refusing recovery writes: reviewed core migrations must be applied first.')

    models = {apps.get_model(label) for label in labels}
    # User group/permission memberships are serialized as M2M values; their
    # through tables must not contain additional, unbacked-up fields either.
    models.update(field.remote_field.through for model in list(models) for field in model._meta.local_many_to_many)
    tables = {model._meta.db_table: {field.column for field in model._meta.local_concrete_fields} for model in models}
    with connection.cursor() as cursor:
        available = set(connection.introspection.table_names(cursor))
        for table, expected in sorted(tables.items()):
            if table not in available:
                raise CommandError(f'Refusing recovery writes: missing backup table {table}.')
            actual = {column.name for column in connection.introspection.get_table_description(cursor, table)}
            if actual != expected:
                raise CommandError(f'Refusing recovery writes: {table} has unmapped or missing columns; review schema and take a full database backup.')
        if connection.vendor == 'postgresql':
            # Unknown tables can cascade deletes or be silently SET NULL. They
            # are absent from our fixture and need a separate reviewed plan.
            names = sorted(tables)
            placeholders = ', '.join(['%s'] * len(names))
            cursor.execute(f'''
                SELECT source_ns.nspname, source.relname, c.conname
                FROM pg_catalog.pg_constraint c
                JOIN pg_catalog.pg_class target ON target.oid = c.confrelid
                JOIN pg_catalog.pg_namespace target_ns ON target_ns.oid = target.relnamespace
                JOIN pg_catalog.pg_class source ON source.oid = c.conrelid
                JOIN pg_catalog.pg_namespace source_ns ON source_ns.oid = source.relnamespace
                WHERE c.contype = 'f' AND target_ns.nspname = current_schema()
                  AND target.relname IN ({placeholders})
                  AND NOT (source_ns.nspname = current_schema() AND source.relname IN ({placeholders}))
                ORDER BY source_ns.nspname, source.relname, c.conname
            ''', names + names)
            if cursor.fetchone():
                raise CommandError('Refusing recovery writes: a table outside the backup plan references recovery data; review foreign keys first.')
