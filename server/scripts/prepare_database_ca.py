"""Build a libpq trust bundle with the official Supabase database root CA.

Source URL is the production SSL download used by Supabase's own dashboard:
supabase/supabase apps/studio/hooks/custom-content/custom-content.json
"""
import os
from pathlib import Path
import ssl
import tempfile

import certifi
import requests

SUPABASE_CA_URL = 'https://supabase-downloads.s3-ap-southeast-1.amazonaws.com/prod/ssl/prod-ca-2021.crt'
DEFAULT_BUNDLE = Path(__file__).resolve().parents[1]/'.certs'/'database-ca.pem'


def prepare_database_ca(destination=DEFAULT_BUNDLE):
    response = requests.get(SUPABASE_CA_URL, timeout=(10, 30), allow_redirects=False)
    response.raise_for_status()
    if response.status_code != 200:
        raise ValueError('The official CA endpoint did not return HTTP 200; no redirect is trusted.')
    vendor_ca = response.content
    if len(vendor_ca) > 65536 or vendor_ca.count(b'-----BEGIN CERTIFICATE-----') != 1 or b'PRIVATE KEY' in vendor_ca:
        raise ValueError('The official download is not a single public CA certificate.')
    # Parse before publishing the bundle. A bad download fails the build;
    # neither TLS verification nor hostname checking is weakened.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=vendor_ca.decode('ascii'))
    bundle = Path(certifi.where()).read_bytes().rstrip()+b'\n'+vendor_ca.strip()+b'\n'
    context.load_verify_locations(cadata=bundle.decode('ascii'))
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, prefix='.database-ca-', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(bundle)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(0o644)  # Public CA certificates, never a private key.
        os.replace(temporary, destination)
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)
    return destination


if __name__ == '__main__':
    if os.getenv('PGSSLROOTCERT'):
        print('Using explicitly configured PGSSLROOTCERT; automatic CA download skipped.')
    else:
        prepare_database_ca()
        print('Prepared PostgreSQL trust bundle with the official Supabase root CA. TLS verification remains enabled.')
