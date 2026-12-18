from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
from unittest import skipUnless
from unittest.mock import Mock, patch

from django.conf import settings
from django.test import SimpleTestCase
import requests

from scripts.prepare_database_ca import SUPABASE_CA_URL, prepare_database_ca


@skipUnless(shutil.which('openssl'), 'OpenSSL is required for certificate-chain verification')
class DatabaseCATests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        local = settings.BASE_DIR/'.local'
        local.mkdir(exist_ok=True)
        cls.folder = tempfile.TemporaryDirectory(dir=local)
        cls.root = Path(cls.folder.name)
        def openssl(*args):
            subprocess.run(['openssl', *args], check=True, capture_output=True, cwd=cls.root)
        openssl('req','-x509','-newkey','rsa:2048','-nodes','-days','2','-subj','/CN=Recovery Fixture Root','-addext','basicConstraints=critical,CA:TRUE','-keyout','root.key','-out','root.pem')
        openssl('req','-new','-newkey','rsa:2048','-nodes','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout','server.key','-out','server.csr')
        openssl('x509','-req','-in','server.csr','-CA','root.pem','-CAkey','root.key','-CAcreateserial','-days','2','-copy_extensions','copy','-out','server.pem')
        cls.certificate = (cls.root/'root.pem').read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()
        super().tearDownClass()

    def test_published_bundle_trusts_the_ca_and_still_rejects_wrong_hostnames(self):
        response = Mock(content=self.certificate,status_code=200)
        output = self.root/'trust'/'database-ca.pem'
        with patch('scripts.prepare_database_ca.requests.get', return_value=response) as download:
            prepare_database_ca(output)
        download.assert_called_once_with(SUPABASE_CA_URL, timeout=(10,30),allow_redirects=False)
        response.raise_for_status.assert_called_once()
        self.assertIn(self.certificate.strip(), output.read_bytes())
        context = ssl.create_default_context(cafile=str(output))
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        correct = subprocess.run(['openssl','verify','-CAfile',str(output),'-verify_hostname','localhost',str(self.root/'server.pem')],capture_output=True)
        self.assertEqual(correct.returncode,0,correct.stderr.decode())
        wrong = subprocess.run(['openssl','verify','-CAfile',str(output),'-verify_hostname','database.invalid',str(self.root/'server.pem')],capture_output=True)
        self.assertNotEqual(wrong.returncode,0)

    def test_http_failure_preserves_the_previous_trust_store(self):
        output = self.root/'unchanged.pem'
        output.write_bytes(self.certificate)
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError('download unavailable')
        with patch('scripts.prepare_database_ca.requests.get',return_value=response), self.assertRaises(requests.HTTPError):
            prepare_database_ca(output)
        self.assertEqual(output.read_bytes(), self.certificate)

    def test_invalid_or_private_key_downloads_are_not_published(self):
        output = self.root/'invalid-download.pem'
        output.write_bytes(self.certificate)
        for content in (b'<html>Access denied</html>',b'-----BEGIN CERTIFICATE-----\nbad\n-----END CERTIFICATE-----',self.certificate+b'-----BEGIN PRIVATE KEY-----'):
            with self.subTest(content_type=content[:25]):
                with patch('scripts.prepare_database_ca.requests.get',return_value=Mock(content=content,status_code=200)), self.assertRaises((ValueError,ssl.SSLError)):
                    prepare_database_ca(output)
                self.assertEqual(output.read_bytes(),self.certificate)

    def test_redirect_is_not_followed_or_published(self):
        output = self.root/'redirect.pem'
        with patch('scripts.prepare_database_ca.requests.get',return_value=Mock(status_code=302,content=self.certificate)) as download, self.assertRaises(ValueError):
            prepare_database_ca(output)
        self.assertFalse(output.exists())
        self.assertFalse(download.call_args.kwargs['allow_redirects'])
