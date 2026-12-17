"""Django email backend that sends transactional mail through Resend."""
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend
from smtplib import SMTPException


class ResendEmailBackend(BaseEmailBackend):
    """Send Django email messages through Resend's HTTP API."""

    api_url = 'https://api.resend.com/emails'

    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently)
        self.api_key = getattr(settings, 'RESEND_API_KEY', '').strip()
        self.from_email = getattr(settings, 'RESEND_FROM_EMAIL', '').strip()
        self.timeout = getattr(settings, 'RESEND_TIMEOUT', 15)

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not self.api_key:
            raise ImproperlyConfigured('Set RESEND_API_KEY to use the Resend email backend.')
        if not self.from_email:
            raise ImproperlyConfigured('Set RESEND_FROM_EMAIL to a verified sender address.')

        sent = 0
        for message in email_messages:
            try:
                sent += int(self._send(message))
            except Exception:
                if not self.fail_silently:
                    raise
        return sent

    def _send(self, message):
        recipients = list(message.to or [])
        if not recipients:
            return False

        payload = {
            'from': self.from_email,
            'to': recipients,
            'subject': message.subject or '',
        }
        if message.cc:
            payload['cc'] = list(message.cc)
        if message.bcc:
            payload['bcc'] = list(message.bcc)
        if message.reply_to:
            payload['reply_to'] = list(message.reply_to)

        html_body = next(
            (content for content, mimetype in reversed(getattr(message, 'alternatives', []))
             if mimetype == 'text/html'),
            None,
        )
        if html_body is not None:
            payload['html'] = html_body
        if message.body:
            payload['text'] = message.body

        if message.attachments:
            raise ValueError('Resend email attachments are not supported by this backend yet.')

        request = urllib.request.Request(
            self.api_url,
            data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
            method='POST',
            headers={
                'Authorization': f'Bearer {self.api_key}',
                'Content-Type': 'application/json',
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                if not 200 <= response.status < 300:
                    raise SMTPException(f'Resend rejected the email (HTTP {response.status}).')
                response.read()
        except urllib.error.HTTPError as error:
            raise SMTPException(f'Resend rejected the email (HTTP {error.code}).') from error
        except urllib.error.URLError as error:
            raise SMTPException('Could not connect to Resend to deliver email.') from error
        return True
