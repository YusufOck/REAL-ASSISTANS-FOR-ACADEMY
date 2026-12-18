"""Offline review of a read-only database inventory; never opens a DB connection."""
import json
import re
from django.db.migrations.loader import MigrationLoader

TABLES = (
    'researcher', 'project', 'project_researcher', 'researcher_skill',
    'notification', 'collaboration_request', 'core_analysisjob', 'core_demodataset',
)


def review_inventory(payload):
    # SQL Editor exports may wrap the single JSON cell in a one-row result.
    if isinstance(payload, list) and len(payload) == 1:
        payload = payload[0]
    if isinstance(payload, dict) and 'recovery_inventory' in payload:
        payload = payload['recovery_inventory']
    if isinstance(payload, str):
        payload = json.loads(payload)
    if not isinstance(payload, dict):
        raise ValueError('Expected the SQL inventory JSON object.')
    counts = payload.get('counts')
    columns = payload.get('columns')
    applied = payload.get('core_migrations') or []
    if not isinstance(counts, dict) or not isinstance(columns, dict) or not isinstance(applied, list):
        raise ValueError('Inventory must include counts, columns and core_migrations.')
    allowed_counts = ('users', 'staff', 'researchers', 'unlinked_users', 'projects')
    if any(type(counts.get(key)) is not int or counts[key] < 0 for key in allowed_counts):
        raise ValueError('Inventory counts must be nonnegative integers.')
    if any(not isinstance(name, str) or not re.fullmatch(r'\d{4}_[a-z0-9_]{1,190}', name) for name in applied):
        raise ValueError('Inventory migration names have an invalid format.')
    if any(not isinstance(names, list) or any(not isinstance(name, str) or not re.fullmatch(r'[a-z_][a-z0-9_]{0,62}', name) for name in names) for table, names in columns.items() if table in TABLES):
        raise ValueError('Inventory column names have an invalid format.')

    loader = MigrationLoader(None)
    leaves = loader.graph.leaf_nodes('core')
    if len(leaves) != 1:
        raise ValueError('Local migration graph has multiple leaves; resolve it first.')
    known = [name for app, name in loader.graph.forwards_plan(leaves[0]) if app == 'core']
    errors = []
    if not applied and (counts['researchers'] or counts['projects']):
        errors.append('Existing application data has no declared core migration history; manual review is required.')
    if len(set(applied)) != len(applied):
        errors.append('Duplicate migration records.')
    unknown = sorted(set(applied) - set(known))
    if unknown:
        errors.append('Inventory includes migrations absent from this checkout: '+', '.join(unknown))
    known_applied = set(applied) & set(known)
    complete_prefix = known_applied == set(known[:len(known_applied)])
    if not complete_prefix:
        errors.append('Applied migrations are not a complete prefix of the local migration history.')
    if counts['staff'] > counts['users'] or counts['unlinked_users'] > counts['users']:
        errors.append('Account counts are inconsistent.')

    differences = {}
    # Unknown branches must still block recovery. Comparing their known prefix
    # is diagnostic only: it exposes extra live fields without inventing their
    # types or treating the unknown migration operations as no-ops.
    comparison_basis = None
    if complete_prefix:
        if known_applied:
            last = known[len(known_applied)-1]
            state = loader.project_state([('core', last)])
            expected = {model._meta.db_table: {field.column for field in model._meta.concrete_fields} for model in state.apps.get_models() if model._meta.db_table in TABLES}
            comparison_basis = last
        else:
            expected = {}
        for table in TABLES:
            actual = set(columns.get(table, []))
            wanted = expected.get(table, set())
            missing, extra = sorted(wanted-actual), sorted(actual-wanted)
            if missing or extra:
                differences[table] = {'missing_columns': missing, 'extra_columns': extra}
        if differences:
            errors.append('Live columns differ from the declared migration state. Do not apply or fake migrations until reviewed.')

    return {
        'review_passed': not errors,
        'counts': {key: counts[key] for key in allowed_counts},
        'errors': errors,
        'column_differences': differences,
        'column_comparison_basis': comparison_basis,
        'column_comparison_diagnostic_only': bool(unknown),
        'pending_migrations': [name for name in known if name not in applied],
        'review_scope': 'Migration history and column names only. Types, constraints, a full backup and a staging rehearsal remain required.',
        'database_writes_performed': False,
    }
