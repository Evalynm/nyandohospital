import json
from dataclasses import asdict

from django.core.management.base import BaseCommand, CommandError

from accounts.integrations.abstract_email_intelligence import (
    EmailIntelligenceError,
    check_email_reputation,
)


class Command(BaseCommand):
    help = 'Check an email address with Abstract Email Intelligence.'

    def add_arguments(self, parser):
        parser.add_argument('email', help='Email address to check.')

    def handle(self, *args, **options):
        try:
            result = check_email_reputation(options['email'])
        except EmailIntelligenceError as error:
            raise CommandError(str(error)) from None
        self.stdout.write(json.dumps(asdict(result), sort_keys=True))
