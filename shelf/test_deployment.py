from unittest.mock import patch
from django.db import DatabaseError
from django.test import TestCase, override_settings


class DeploymentTests(TestCase):
    def test_health_checks_database(self):
        response = self.client.get('/healthz/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})

    def test_health_hides_database_failure(self):
        with patch('django.db.connection.cursor', side_effect=DatabaseError('secret detail')):
            response = self.client.get('/healthz/')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'status': 'unavailable'})

    @override_settings(SECURE_SSL_REDIRECT=True, SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'))
    def test_proxy_https_no_redirect_loop_and_sets_csrf(self):
        response = self.client.get('/', HTTP_X_FORWARDED_PROTO='https')
        self.assertEqual(response.status_code, 200)
        self.assertIn('csrftoken', response.cookies)
        self.assertEqual(self.client.get('/').status_code, 301)
        self.assertEqual(self.client.get('/healthz/').status_code, 200)

    @override_settings(ALLOWED_HOSTS=['student8.softclub.tj', '127.0.0.1'], DEBUG=False)
    def test_domain_accepts_only_configured_hosts(self):
        self.assertEqual(self.client.get('/healthz/', HTTP_HOST='student8.softclub.tj').status_code, 200)
        self.assertEqual(self.client.get('/healthz/', HTTP_HOST='untrusted.example').status_code, 400)
