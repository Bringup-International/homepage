import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def copy_database(source, destination):
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
        with closing(sqlite3.connect(destination)) as target:
            db.backup(target)
            if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise CommandError("SQLite integrity check failed.")
            if target.execute("PRAGMA foreign_key_check").fetchone():
                raise CommandError("Broken foreign key in snapshot.")
            target.execute("SELECT id FROM portal_entry LIMIT 1")


class Command(BaseCommand):
    help = (
        "Snapshot local SQLite or restore a verified snapshot to a new isolated folder."
    )
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--restore", metavar="SNAPSHOT_ID")

    def handle(self, *args, **options):
        if settings.DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError("Use Cloud SQL backups for PostgreSQL.")
        root = Path(settings.DATA).resolve()
        restore = options["restore"]
        source = root / "local.sqlite3"
        if restore is not None:
            if len(restore) != 32 or any(c not in "0123456789abcdef" for c in restore):
                raise CommandError("Invalid snapshot ID.")
            source = root / f"snapshot-{restore}" / "local.sqlite3"
        if not source.is_file() or source.resolve() != source:
            raise CommandError("Local SQLite source missing or redirected.")
        identifier = uuid4().hex
        folder = root / (("restore-" if restore else "snapshot-") + identifier)
        try:
            if restore:
                expected = (
                    source.with_suffix(".sha256").read_text(encoding="ascii").strip()
                )
                if digest(source) != expected:
                    raise CommandError("Snapshot checksum mismatch.")
            folder.mkdir(mode=0o700)
            output = folder / "local.sqlite3"
            copy_database(source, output)
            output.with_suffix(".sha256").write_text(digest(output), encoding="ascii")
        except (OSError, sqlite3.Error, UnicodeError) as exc:
            raise CommandError("Unable to create verified database copy.") from exc
        self.stdout.write(f"Verified {folder}")
