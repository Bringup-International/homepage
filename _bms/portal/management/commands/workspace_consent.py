"""One-time consent on a trusted workstation. Never runs on server startup."""

import json
import os
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from google_auth_oauthlib.flow import InstalledAppFlow
from portal.workspace import SCOPES


class Command(BaseCommand):
    help = (
        "Authorize one dedicated mailbox or report owner using a Desktop OAuth client."
    )

    def add_arguments(self, parser):
        parser.add_argument("service", choices=list(SCOPES))
        parser.add_argument("client_json", type=Path)

    def handle(self, service, client_json, **options):
        if client_json.resolve().is_relative_to(settings.BASE.parent):
            raise CommandError("Keep OAuth clients outside the repository.")
        dest = settings.DATA / f"{service}-credentials.json"
        if dest.exists():
            raise CommandError("Credential file exists. Rotate explicitly.")
        flow = InstalledAppFlow.from_client_secrets_file(
            str(client_json), scopes=[SCOPES[service]], autogenerate_code_verifier=True
        )
        creds = flow.run_local_server(
            host="127.0.0.1", port=0, prompt="consent", timeout_seconds=180
        )
        if not creds.refresh_token:
            raise CommandError("No refresh token returned.")
        data = json.loads(creds.to_json())
        data.pop("token", None)
        with os.fdopen(
            os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
        ) as f:
            json.dump(data, f)
        self.stdout.write(f"Saved in {dest}. Keep private.")
