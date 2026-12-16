import sqlite3
from contextlib import closing
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase


class SnapshotTests(SimpleTestCase):
    def test_restore_isolated_and_checksum(self):
        with TemporaryDirectory() as directory, self.settings(DATA=Path(directory)):
            root = Path(directory)
            live = root / "local.sqlite3"
            with closing(sqlite3.connect(live)) as db:
                db.executescript("""
                    CREATE TABLE portal_entry (id INTEGER PRIMARY KEY, cents INTEGER);
                    CREATE TABLE documents (entry REFERENCES portal_entry(id), pdf BLOB);
                    INSERT INTO portal_entry VALUES (1, 1250);
                    INSERT INTO documents VALUES (1, X'25504446');
                """)
                call_command("local_snapshot", stdout=StringIO())
                db.executescript("INSERT INTO portal_entry VALUES (2, 99);")
            folder = next(root.glob("snapshot-*"))
            key = folder.name.removeprefix("snapshot-")
            call_command("local_snapshot", restore=key, stdout=StringIO())
            restored = next(root.glob("restore-*/local.sqlite3"))
            with closing(sqlite3.connect(restored)) as db:
                self.assertEqual(
                    db.execute("SELECT * FROM portal_entry").fetchall(), [(1, 1250)]
                )
                self.assertEqual(
                    db.execute("SELECT pdf FROM documents").fetchone(), (b"%PDF",)
                )
            with closing(sqlite3.connect(live)) as db:
                self.assertEqual(
                    db.execute("SELECT SUM(cents) FROM portal_entry").fetchone(),
                    (1349,),
                )
            (folder / "local.sqlite3").write_bytes(b"damaged")
            with self.assertRaisesMessage(CommandError, "checksum"):
                call_command("local_snapshot", restore=key)
            self.assertEqual(len(list(root.glob("restore-*"))), 1)

    def test_invalid_source(self):
        with TemporaryDirectory() as directory, self.settings(DATA=Path(directory)):
            with self.assertRaises(CommandError):
                call_command("local_snapshot", restore="../")
            with self.assertRaises(CommandError):
                call_command("local_snapshot")
            self.assertFalse(list(Path(directory).iterdir()))
