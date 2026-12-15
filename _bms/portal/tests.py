from django.test import TestCase, Client, LiveServerTestCase
from django.core import mail
from django.core.exceptions import ValidationError, PermissionDenied
from django.utils.timezone import now
from datetime import timedelta
from . import models as m, services
import io, random, os
from decimal import Decimal

signup = dict(
    first_name="Test",
    last_name="Lee",
    email="test@example.org",
    phone="+12025550101",
    street="Sample Street",
    city="Seattle",
    region="WA",
    postal="98101",
    country="US",
    kind="Individual",
    language="ko",
    accept="on",
    consent="on",
    password1="Example-Pass-329!",
    password2="Example-Pass-329!",
)
header = "source,external,date,amount,method,memo\n"


class Flow(TestCase):
    def join(self):
        self.client.post("/signup", signup)
        self.assertEqual(len(mail.outbox), 1)
        link = mail.outbox[0].body
        self.assertFalse(m.Member.objects.exists())
        self.assertEqual(self.client.get(link).status_code, 200)
        self.assertEqual(self.client.post(link).status_code, 302)
        self.assertEqual(self.client.post(link).status_code, 404)
        self.user = m.User.objects.get(email=signup["email"])
        self.member = self.user.profile.member
        self.assertEqual(str(self.member), "BU-000001")
        self.client.force_login(self.user)

    def test_signup(self):
        for key in signup:
            with self.subTest(key=key):
                from django.core.cache import cache

                cache.clear()
                self.client.post("/signup", {**signup, key: ""})
                self.assertFalse(m.User.objects.exists())
        self.join()
        self.assertEqual(m.Consent.objects.count(), 1)
        self.assertFalse(self.user.profile.news)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.assertEqual(self.client.get("/profile").status_code, 200)
        self.client.post("/signup", signup)
        self.assertEqual(m.Member.objects.count(), 1)

    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    def test_report(self):
        self.join()
        self.client.post(
            "/dashboard",
            dict(amount="-2", fund="General", method="Zelle", date="2026-12-31"),
        )
        self.assertFalse(m.Claim.objects.exists())
        self.client.post(
            "/dashboard",
            dict(amount="12.34", fund="General", method="Zelle", date="2026-12-31"),
        )
        c = m.Claim.objects.get()
        admin = m.User.objects.create_superuser("admin", password=None)
        data = header + f"bank,1,2026-12-31,12.34,Zelle,{self.member} {c.ref}\n"
        with self.assertRaises(PermissionDenied):
            services.ingest(self.user, io.StringIO(data))
        self.assertEqual(services.ingest(admin, io.StringIO(data)), 1)
        self.assertEqual(services.ingest(admin, io.StringIO(data)), 0)
        with self.assertRaises(ValidationError):
            services.ingest(admin, io.StringIO(data.replace("12.34", "22.00")))
        self.assertEqual(m.Entry.objects.get().claim, c)
        qs = m.Entry.objects.all()
        with self.assertRaises(ValidationError):
            services.issue(admin, qs)
        with self.assertRaises(PermissionDenied):
            services.confirm(self.user, qs)
        services.confirm(admin, qs)
        services.issue(admin, qs)
        with self.assertRaises(ValidationError):
            services.issue(admin, qs)
        r = m.Receipt.objects.get()
        path = f"/receipt/{r.pk}"
        self.assertTrue(self.client.get(path).content.startswith(b"%PDF"))
        self.client.force_login(m.User.objects.create_user("other"))
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get("/summary").status_code, 403)
        self.client.force_login(admin)
        self.assertContains(self.client.get("/summary"), "12.34")
        for url in [
            "/admin/",
            "/import",
            "/admin/portal/entry/",
            "/admin/portal/receipt/",
        ]:
            self.assertEqual(self.client.get(url).status_code, 200)
        services.void(admin, m.Receipt.objects.all())
        self.assertEqual(self.client.get(path).status_code, 404)
        services.issue(admin, qs)
        self.assertEqual(m.Receipt.objects.count(), 2)

    def test_bulk(self):
        admin = m.User.objects.create_superuser("admin")
        donor = m.Donor.objects.create(name="Example")
        rng = random.Random(os.getenv("BMS_SEED", "0"))
        for i in range(101):
            data = dict(
                amount=Decimal(rng.randint(1, 100000)) / 100,
                date="2026-12-31" if i < 100 else "2027-01-01",
                method="Check",
            )
            c = m.Claim.objects.create(donor=donor, fund="General", **data)
            m.Entry.objects.create(source="bank", external=str(i), claim=c, **data)
        services.confirm(admin, m.Entry.objects.all())
        self.assertEqual(services.issue(admin, m.Entry.objects.all()), 2)
        r = m.Receipt.objects.first()
        self.assertEqual(len(r.snapshot["items"]), 100)
        self.assertEqual(
            sum(Decimal(x[3]) for x in r.snapshot["items"]),
            Decimal(r.snapshot["total"]),
        )
        self.assertEqual(bytes(r.document).count(b"/Type /Page\n"), 4)

    def test_contact(self):
        data = dict(topic="account", message="hello", email="reply@example.org")
        self.assertEqual(
            Client(enforce_csrf_checks=True).post("/contact", data).status_code, 403
        )
        self.assertEqual(self.client.post("/contact", data).status_code, 200)
        self.assertEqual(mail.outbox[0].reply_to, [data["email"]])
        self.assertEqual(mail.outbox[0].to, ["contact@bringupus.org"])
        self.assertEqual(
            self.client.post("/contact", {**data, "topic": "bogus"}).status_code, 400
        )

    def test_volunteer(self):
        self.join()
        e = m.Event.objects.create(
            name="Example", program="General", starts=now() + timedelta(days=2)
        )
        for i in range(2):
            self.client.post(f"/attend/{e.pk}")
        self.assertEqual(m.Volunteer.objects.count(), 1)


class Browser(LiveServerTestCase):
    def test_mobile(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path="/usr/bin/google-chrome")
            page = browser.new_page()
            page.set_default_timeout(3000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            for width in [
                320,
                390,
                768,
                1160,
                1440,
                random.Random(os.getenv("BMS_SEED", "0")).randint(320, 1700),
            ]:
                page.set_viewport_size({"width": width, "height": 820})
                page.goto(self.live_server_url)
                for lang in ["ko", "en"]:
                    page.locator("[data-language=" + lang + "]").click()
                    self.assertTrue(
                        page.evaluate(
                            "document.documentElement.scrollWidth<=innerWidth"
                        ),
                        width,
                    )
                    self.assertTrue(page.locator("#email").is_visible())
            page.fill("#email", "test@example.org")
            page.fill("#message", "테스트")
            page.locator("#inquiry button").click()
            page.wait_for_function(
                "document.querySelector('#sent').textContent.includes('preview')"
            )
            page.goto(self.live_server_url + "/signup")
            self.assertTrue(page.locator("#id_accept").is_visible())
            self.assertFalse(errors, errors)
            browser.close()


class Matching(TestCase):
    def test_variants(self):
        user = m.User.objects.create_superuser("finance")
        profile = m.Profile.objects.create(
            user=user,
            kind="Individual",
            phone="+12025550101",
            street="A",
            city="B",
            region="WA",
            postal="98101",
        )
        member = m.Member.objects.create(profile=profile)
        donor = m.Donor.objects.create(member=member, name="Example")
        for method in ["Zelle", "Check", "Venmo"]:
            c = m.Claim.objects.create(
                donor=donor,
                amount="40.00",
                date="2026-12-31",
                method=method,
                fund="General",
            )
            for amount in ["40.00", "41.00"]:
                for who in [str(member), "BU-000002", ""]:
                    for ref in [c.ref, "G-000000000000", ""]:
                        e = m.Entry(
                            method=method, amount=Decimal(amount), memo=f"{who} {ref}"
                        )
                        expected = (
                            c
                            if amount == "40.00" and who == str(member) and ref == c.ref
                            else None
                        )
                        self.assertEqual(e.candidate(), expected)

    def test_rollback(self):
        staff = m.User.objects.create_superuser("finance")
        for bad in ["0", "-1", "1.001", "NaN", "Infinity", "10000000000.00"]:
            data = (
                header
                + "bank,one,2026-01-01,10,Zelle,\n"
                + f"bank,two,2026-01-02,{bad},Check,\n"
            )
            with self.assertRaises(ValidationError):
                services.ingest(staff, io.StringIO(data))
            self.assertEqual(m.Entry.objects.count(), 0)

    def test_contact_throttle(self):
        from django.core.cache import cache

        cache.clear()
        for i in range(10):
            self.assertEqual(self.client.post("/contact", {}).status_code, 400)
        self.assertEqual(self.client.post("/contact", {}).status_code, 429)
        cache.clear()
