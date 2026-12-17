import json
from io import BytesIO, StringIO
from urllib.error import HTTPError
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from accounts.integrations.abstract_email_intelligence import (
    EmailIntelligenceAuthenticationError,
    EmailIntelligenceQuotaError,
    EmailIntelligenceRateLimitError,
    EmailIntelligenceUpstreamError,
    InvalidEmailInput,
    MissingEmailIntelligenceAPIKey,
    check_email_reputation,
)


API_KEY = 'test-only-key'
SAMPLE_RESPONSE = {
    'email_address': 'hello@abstractapi.com',
    'email_deliverability': {
        'status': 'deliverable',
        'status_detail': 'valid_email',
        'is_format_valid': True,
        'is_smtp_valid': True,
        'is_mx_valid': True,
    },
    'email_quality': {'score': 0.8, 'is_disposable': False},
    'email_risk': {'address_risk_status': 'low', 'domain_risk_status': 'low'},
}


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


@override_settings(ABSTRACT_EMAIL_REPUTATION_API_KEY=API_KEY)
class AbstractEmailIntelligenceTests(SimpleTestCase):
    @patch('accounts.integrations.abstract_email_intelligence.urlopen')
    def test_client_uses_bearer_header_and_returns_minimal_result(self, mock_urlopen):
        mock_urlopen.return_value = FakeResponse(json.dumps(SAMPLE_RESPONSE).encode('utf-8'))

        result = check_email_reputation('  hello@abstractapi.com  ')

        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.full_url, 'https://emailreputation.abstractapi.com/v1/?fields=email_deliverability%2Cemail_quality%2Cemail_risk')
        self.assertEqual(request.get_header('Authorization'), f'Bearer {API_KEY}')
        self.assertNotIn(API_KEY, request.full_url)
        self.assertEqual(json.loads(request.data), {'email': 'hello@abstractapi.com'})
        self.assertEqual(mock_urlopen.call_args.kwargs['timeout'], 10)
        self.assertEqual(result.deliverability_status, 'deliverable')
        self.assertEqual(result.quality_score, 0.8)
        self.assertFalse(result.is_disposable)

    @patch('accounts.integrations.abstract_email_intelligence.urlopen')
    def test_missing_or_unknown_response_values_remain_none_or_unknown(self, mock_urlopen):
        mock_urlopen.return_value = FakeResponse(json.dumps({
            'email_address': 'hello@abstractapi.com',
            'email_deliverability': {'status': 'unknown'},
        }).encode('utf-8'))

        result = check_email_reputation('hello@abstractapi.com')

        self.assertEqual(result.deliverability_status, 'unknown')
        self.assertIsNone(result.deliverability_detail)
        self.assertIsNone(result.is_smtp_valid)
        self.assertIsNone(result.quality_score)
        self.assertIsNone(result.domain_risk_status)

    @patch('accounts.integrations.abstract_email_intelligence.urlopen')
    def test_invalid_email_is_rejected_before_network_call(self, mock_urlopen):
        with self.assertRaises(InvalidEmailInput):
            check_email_reputation('not-an-email')
        mock_urlopen.assert_not_called()

    @override_settings(ABSTRACT_EMAIL_REPUTATION_API_KEY='')
    @patch('accounts.integrations.abstract_email_intelligence.urlopen')
    def test_missing_key_is_reported_without_network_call(self, mock_urlopen):
        with self.assertRaises(MissingEmailIntelligenceAPIKey):
            check_email_reputation('hello@abstractapi.com')
        mock_urlopen.assert_not_called()

    def assert_http_error(self, status, exception_type):
        body = BytesIO(b'{"error":"details omitted"}')
        error = HTTPError('https://emailreputation.abstractapi.com/v1/', status, 'failure', {}, body)
        with patch('accounts.integrations.abstract_email_intelligence.urlopen', side_effect=error):
            with self.assertRaises(exception_type):
                check_email_reputation('hello@abstractapi.com')

    def test_authentication_rate_limit_quota_and_upstream_errors_are_distinguished(self):
        self.assert_http_error(401, EmailIntelligenceAuthenticationError)
        self.assert_http_error(429, EmailIntelligenceRateLimitError)
        self.assert_http_error(422, EmailIntelligenceQuotaError)
        self.assert_http_error(503, EmailIntelligenceUpstreamError)

    @patch('accounts.integrations.abstract_email_intelligence.urlopen')
    def test_network_timeout_and_malformed_response_are_upstream_errors(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError
        with self.assertRaises(EmailIntelligenceUpstreamError):
            check_email_reputation('hello@abstractapi.com')

        mock_urlopen.side_effect = None
        mock_urlopen.return_value = FakeResponse(b'not-json')
        with self.assertRaises(EmailIntelligenceUpstreamError):
            check_email_reputation('hello@abstractapi.com')

    @patch('accounts.integrations.abstract_email_intelligence.urlopen')
    def test_management_command_outputs_result_and_maps_client_errors(self, mock_urlopen):
        mock_urlopen.return_value = FakeResponse(json.dumps(SAMPLE_RESPONSE).encode('utf-8'))
        output = StringIO()

        call_command('check_email_reputation', 'hello@abstractapi.com', stdout=output)

        self.assertEqual(json.loads(output.getvalue())['deliverability_status'], 'deliverable')
        mock_urlopen.side_effect = HTTPError('https://emailreputation.abstractapi.com/v1/', 401, 'failure', {}, BytesIO(b''))
        with self.assertRaises(CommandError):
            call_command('check_email_reputation', 'hello@abstractapi.com', stdout=StringIO())
