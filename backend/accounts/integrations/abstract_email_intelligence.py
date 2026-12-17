"""Server-side client for Abstract Email Intelligence."""

import json
from dataclasses import dataclass
from typing import Any, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator


ENDPOINT = 'https://emailreputation.abstractapi.com/v1/'
TIMEOUT_SECONDS = 10
RESPONSE_FIELDS = 'email_deliverability,email_quality,email_risk'


class EmailIntelligenceError(Exception):
    """Base error raised by the Abstract Email Intelligence integration."""


class InvalidEmailInput(EmailIntelligenceError):
    """The email address is missing or malformed."""


class MissingEmailIntelligenceAPIKey(EmailIntelligenceError):
    """The server-side API key has not been configured."""


class EmailIntelligenceAuthenticationError(EmailIntelligenceError):
    """Abstract rejected the configured API key."""


class EmailIntelligenceRateLimitError(EmailIntelligenceError):
    """Abstract's request rate limit was reached."""


class EmailIntelligenceQuotaError(EmailIntelligenceError):
    """The Abstract account has insufficient API credits."""


class EmailIntelligenceUpstreamError(EmailIntelligenceError):
    """The upstream service or its response was unavailable or invalid."""


@dataclass(frozen=True)
class EmailIntelligenceResult:
    email_address: Optional[str]
    deliverability_status: Optional[str]
    deliverability_detail: Optional[str]
    is_format_valid: Optional[bool]
    is_smtp_valid: Optional[bool]
    is_mx_valid: Optional[bool]
    quality_score: Optional[float]
    is_disposable: Optional[bool]
    address_risk_status: Optional[str]
    domain_risk_status: Optional[str]


def _email_block(payload: dict[str, Any], block_name: str) -> dict[str, Any]:
    block = payload.get(block_name)
    return block if isinstance(block, dict) else {}


def _optional_string(value: Any) -> Optional[str]:
    return value if isinstance(value, str) else None


def _optional_bool(value: Any) -> Optional[bool]:
    return value if isinstance(value, bool) else None


def _optional_float(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _parse_result(payload: Any) -> EmailIntelligenceResult:
    if not isinstance(payload, dict):
        raise EmailIntelligenceUpstreamError('Abstract returned an invalid response.')

    deliverability = _email_block(payload, 'email_deliverability')
    quality = _email_block(payload, 'email_quality')
    risk = _email_block(payload, 'email_risk')
    return EmailIntelligenceResult(
        email_address=_optional_string(payload.get('email_address')),
        deliverability_status=_optional_string(deliverability.get('status')),
        deliverability_detail=_optional_string(deliverability.get('status_detail')),
        is_format_valid=_optional_bool(deliverability.get('is_format_valid')),
        is_smtp_valid=_optional_bool(deliverability.get('is_smtp_valid')),
        is_mx_valid=_optional_bool(deliverability.get('is_mx_valid')),
        quality_score=_optional_float(quality.get('score')),
        is_disposable=_optional_bool(quality.get('is_disposable')),
        address_risk_status=_optional_string(risk.get('address_risk_status')),
        domain_risk_status=_optional_string(risk.get('domain_risk_status')),
    )


def check_email_reputation(email: str) -> EmailIntelligenceResult:
    """Check one address without logging or exposing the API key."""
    if not isinstance(email, str):
        raise InvalidEmailInput('Enter a valid email address.')
    normalized_email = email.strip()
    try:
        EmailValidator()(normalized_email)
    except ValidationError:
        raise InvalidEmailInput('Enter a valid email address.') from None

    api_key = getattr(settings, 'ABSTRACT_EMAIL_REPUTATION_API_KEY', '').strip()
    if not api_key:
        raise MissingEmailIntelligenceAPIKey(
            'Set ABSTRACT_EMAIL_REPUTATION_API_KEY in the server environment.'
        )

    url = f'{ENDPOINT}?{urlencode({"fields": RESPONSE_FIELDS})}'
    request = Request(
        url,
        data=json.dumps({'email': normalized_email}).encode('utf-8'),
        headers={
            'Accept': 'application/json',
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        },
        method='POST',
    )
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode('utf-8'))
    except HTTPError as error:
        if error.code == 401:
            raise EmailIntelligenceAuthenticationError(
                'Abstract rejected the API key. Check the server configuration.'
            ) from None
        if error.code == 429:
            raise EmailIntelligenceRateLimitError(
                'Abstract rate limit reached. Try again later.'
            ) from None
        if error.code in (403, 422):
            raise EmailIntelligenceQuotaError(
                'Abstract reports that the account has insufficient API credits.'
            ) from None
        raise EmailIntelligenceUpstreamError(
            f'Abstract request failed with HTTP {error.code}.'
        ) from None
    except (URLError, TimeoutError, OSError):
        raise EmailIntelligenceUpstreamError(
            'Could not reach Abstract Email Intelligence.'
        ) from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise EmailIntelligenceUpstreamError(
            'Abstract returned an invalid response.'
        ) from None

    return _parse_result(payload)
