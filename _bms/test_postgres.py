"""Windows integration checks with an isolated disposable PostgreSQL cluster."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    import pgserver
    import shutil
    import tzdata
    from psycopg.conninfo import conninfo_to_dict

    # The Windows pgserver wheel omits the server's IANA timezone directory.
    zones = Path(pgserver.__file__).parent / "pginstall/share/postgresql/timezone"
    if os.name == "nt" and not zones.exists():
        shutil.copytree(Path(tzdata.__file__).parent / "zoneinfo", zones,
                        ignore=shutil.ignore_patterns("*.py", "__pycache__"))

    with TemporaryDirectory() as root:
        os.environ["BMS_DATA"] = root
        os.environ.pop("BMS_SMTP_HOST", None)
        os.environ["DJANGO_SETTINGS_MODULE"] = "config"
        import config
        import django
        from django.core.management import call_command
        from django.db import connections

        with pgserver.get_server(Path(root) / "cluster") as server:
            cfg = conninfo_to_dict(server.get_uri())
            if cfg.get("host") not in ("localhost", "127.0.0.1", "::1"):
                raise RuntimeError("Expected a disposable loopback PostgreSQL instance")
            config.DATABASES = {
                "default": {
                    "ENGINE": "django.db.backends.postgresql",
                    "HOST": cfg["host"],
                    "PORT": cfg["port"],
                    "USER": cfg.get("user", "postgres"),
                    "NAME": "postgres",
                }
            }
            config.CACHES = {
                "default": {
                    "BACKEND": "django.core.cache.backends.db.DatabaseCache",
                    "LOCATION": "bringup_cache",
                }
            }
            django.setup()
            try:
                call_command(
                    "test",
                    "portal.tests",
                    "portal.test_accounts",
                    "portal.test_roles",
                    "portal.test_workspace",
                    "portal.test_import",
                    interactive=False,
                )
            finally:
                connections.close_all()


if __name__ == "__main__":
    main()
