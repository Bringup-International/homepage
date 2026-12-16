"""Read-only mobile demo using disposable fixtures and no application endpoints."""

import argparse
import ipaddress
import os
import re
import tempfile
import time
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def build():
    import django

    django.setup()
    from django.core.management import call_command
    from django.db import connections
    from django.test import Client
    from django.utils.timezone import localdate, now
    from portal import models as m
    from portal.views import record

    call_command("migrate", interactive=False, verbosity=0)
    user = m.User.objects.create_user(
        "demo@example.org", "demo@example.org", first_name="Demo", last_name="Kim"
    )
    p = m.Profile.objects.create(
        user=user,
        kind="Individual",
        phone="+12025550101",
        street="123 Example Street",
        city="Seattle",
        region="WA",
        postal="98101",
        language="ko",
    )
    record(p, "signup")
    donor = m.Donor.objects.create(
        member=m.Member.objects.create(profile=p), name="Demo Kim"
    )
    receipt = m.Receipt.objects.create(
        donor=donor,
        snapshot={"year": localdate().year, "total": "150.00"},
        document=b"",
    )
    for n, (amount, method, fund) in enumerate(
        [
            (100, "Zelle", "Relief"),
            (50, "Check", "Development"),
            (25, "Venmo", "General"),
        ]
    ):
        data = dict(
            date=max(
                localdate().replace(month=1, day=1),
                localdate() - timedelta(days=30 - 14 * n),
            ),
            amount=amount,
            method=method,
        )
        claim = m.Claim.objects.create(donor=donor, fund=fund, **data)
        if n < 2:
            item = m.Entry.objects.create(
                source="demo", external=str(n), claim=claim, confirmed=True, **data
            )
            m.Allocation.objects.create(entry=item, receipt=receipt)
    m.Event.objects.create(
        name="Community Day", program="General", starts=now() + timedelta(days=10)
    )
    client = Client()
    pages = {
        "/logo.png": (Path(__file__).resolve().parent.parent / "logo.png").read_bytes()
    }
    for path in [
        "/signup",
        "/member-login",
        "/dashboard",
        "/profile",
        "/account/name",
        "/account/email",
        "/account/password",
        "/account/withdraw",
    ]:
        if path == "/dashboard":
            client.force_login(user)
        for language in ("ko", "en"):
            response = client.get(path, {"lang": language})
            if response.status_code != 200:
                raise RuntimeError(path)
            html = response.content.decode()
            html = re.sub(r'<input[^>]*name="csrfmiddlewaretoken"[^>]*>', "", html)
            html = re.sub(r"<(input|select|button)\b", r"<\1 disabled", html)
            html = re.sub(r'href="/receipt/\d+"', 'aria-disabled="true"', html)
            html = (
                html.replace('href="/"', 'href="/dashboard"')
                .replace("테스트 전용", "읽기 전용")
                .replace("Test only", "Read only")
            )
            html = re.sub(r'href="(/[^"?]+)"', rf'href="\1?lang={language}"', html)
            pages[f"{path}?lang={language}"] = html.encode()
        pages[path] = pages[path + "?lang=ko"]
    pages["/"] = pages["/dashboard"]
    for language in ("ko", "en"):
        pages[f"/?lang={language}"] = pages[f"/dashboard?lang={language}"]
    connections.close_all()
    return pages


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--address", type=ipaddress.IPv4Address, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8011)
    args = parser.parse_args()
    if not args.address.is_private or args.address.is_unspecified:
        parser.error("Use a private interface address")
    network = ipaddress.ip_network(f"{args.address}/24", strict=False)
    with tempfile.TemporaryDirectory() as root:
        os.environ.update(
            BMS_DATA=root, BMS_SMTP_HOST="", DJANGO_SETTINGS_MODULE="config"
        )
        pages = build()

    class Preview(BaseHTTPRequestHandler):
        def do_GET(self):
            key = self.path
            if (
                ipaddress.ip_address(self.client_address[0]) not in network
                or key not in pages
            ):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header(
                "Content-Type",
                "image/png" if key == "/logo.png" else "text/html; charset=utf-8",
            )
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; form-action 'none'; frame-ancestors 'none'",
            )
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(pages[key])

    with ThreadingHTTPServer((str(args.address), args.port), Preview) as server:
        server.timeout = 2
        end = time.monotonic() + 14400
        while time.monotonic() < end:
            server.handle_request()
