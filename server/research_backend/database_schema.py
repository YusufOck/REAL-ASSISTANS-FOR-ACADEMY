"""Select a clean recovery namespace without falling back to legacy tables."""
import re
from django.core.exceptions import ImproperlyConfigured


def recovery_schema_options(schema):
    if not schema:
        return {}
    if not isinstance(schema, str) or not re.fullmatch(r'researchos_recovery_[a-z0-9_]{1,40}', schema):
        raise ImproperlyConfigured('DATABASE_SCHEMA must be a researchos_recovery_ namespace with lowercase letters, digits or underscores.')
    # No public fallback: a missing new table must never resolve to old data.
    # pg_catalog remains implicitly available for standard PostgreSQL types.
    return {'options': f'-c search_path={schema}'}


def recovery_token_issuer(schema):
    if not schema:
        return None
    recovery_schema_options(schema)
    # New auth IDs can overlap old IDs. Old signed tokens must not acquire the
    # identity of a new account just because both databases use the same key.
    return f'researchos:{schema}'
