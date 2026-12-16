from django.test import TestCase, Client, LiveServerTestCase
from django.core import mail
from django.core.exceptions import ValidationError, PermissionDenied
from django.utils.timezone import now
from datetime import timedelta
from . import models as m, services
import io, random, os
from decimal import Decimal
from unittest.mock import patch
from .views import policy_version

signup = dict(
    policy=policy_version(),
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
        self.assertEqual(str(self.member), f"BU-{self.member.pk:06d}")
        self.client.force_login(self.user)

    def test_welcome_after_verification(self):
        self.client.post("/signup", signup)
        link = mail.outbox[0].body
        self.client.get(link)
        self.assertEqual(len(mail.outbox), 1)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.post(link).status_code, 302)
            self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.client.post(link).status_code, 404)
        self.assertEqual(len(mail.outbox), 2)
        welcome = mail.outbox[-1]
        self.assertEqual(welcome.to, [signup["email"]])
        self.assertIn(f"회원번호는 {m.Member.objects.get()}", welcome.body)
        self.assertIn("/member-login?lang=ko", welcome.body)
        self.assertNotIn(signup["phone"], welcome.body)
        self.assertNotIn(link, welcome.body)

    def test_welcome_failure_keeps_membership(self):
        self.client.post("/signup", {**signup, "language": "en"})
        with (
            patch("portal.views.EmailMessage.send", side_effect=OSError),
            self.captureOnCommitCallbacks(execute=True),
        ):
            self.client.post(mail.outbox[0].body)
        self.assertTrue(m.User.objects.get().is_active)
        self.assertEqual(m.Member.objects.count(), 1)
        self.assertTrue(m.Audit.objects.filter(action="welcome_failed").exists())

    def test_policy_change(self):
        with patch("portal.views.terms", "Draft v2"):
            self.client.post("/signup", signup)
            self.assertFalse(m.User.objects.exists())
        self.join()
        original = m.Consent.objects.get().snapshot
        with patch("portal.views.terms", "Draft v2"):
            self.assertContains(self.client.get("/profile"), "Draft v2")
            self.client.post("/profile", {**signup, "city": "New city"})
            self.assertEqual(m.Profile.objects.get().city, "Seattle")
            current = {**signup, "policy": policy_version()}
            self.client.post("/profile", {**current, "accept": ""})
            self.assertEqual(m.Consent.objects.count(), 1)
            self.assertEqual(self.client.post("/profile", current).status_code, 302)
            self.assertEqual(m.Consent.objects.last().snapshot["event"], "renewal")
            self.client.post("/profile", {**current, "news": "on"})
            self.assertEqual(m.Consent.objects.last().snapshot["event"], "preferences")
            self.assertEqual(m.Consent.objects.first().snapshot, original)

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

    def test_ambiguous_payments_and_review_queue(self):
        self.join()
        staff = m.User.objects.create_superuser("reviewer")
        self.client.force_login(staff)
        claim = m.Claim.objects.create(
            donor=self.member.donor,
            amount="40.00",
            date="2026-12-12",
            method="Venmo",
            fund="General",
        )
        data = header + "".join(
            f"bank,{i},2026-12-12,40.00,Venmo,{self.member} {claim.ref}\n"
            for i in (1, 2, 3, 3)
        )
        plan = services.plan_import(staff, io.StringIO(data))
        self.assertEqual((plan["unmatched"], plan["duplicates"]), (3, 1))
        self.assertEqual(plan["reasons"], {"동일 신고에 여러 거래": 3})
        services.ingest(staff, io.StringIO(data), expected=plan)
        entries = m.Entry.objects.all()
        self.assertEqual(entries.filter(claim=None).count(), 3)
        self.assertEqual(entries.filter(import_exception="multiple").count(), 3)
        reviewer = m.User.objects.create_superuser("independent")
        with self.assertRaisesMessage(ValidationError, "Assign a claim"):
            services.confirm(reviewer, entries)
        first = entries.get(external="1")
        first.claim = claim
        first.save()

        def queue(state):
            response = self.client.get(
                "/admin/portal/entry/", {"reconciliation": state}
            )
            self.assertEqual(response.status_code, 200)
            return set(
                response.context["cl"].queryset.values_list("external", flat=True)
            )

        self.assertEqual(queue("unmatched"), {"2", "3"})
        self.assertEqual(queue("pending"), {"1"})
        self.assertEqual(queue("confirmed"), set())
        services.confirm(reviewer, entries.filter(pk=first.pk))
        self.assertEqual(queue("confirmed"), {"1"})
        self.assertEqual(queue("pending"), set())

    def test_member_history_permissions(self):
        from django.contrib.auth.models import Permission

        self.join()
        other = m.Donor.objects.create(name="Other")
        for donor, amount in [(self.member.donor, "12.21"), (other, "99.98")]:
            data = dict(date="2026-10-01", amount=amount, method="Check")
            claim = m.Claim.objects.create(donor=donor, fund="General", **data)
            m.Entry.objects.create(
                source="bank",
                external=str(donor.pk),
                claim=claim,
                confirmed=True,
                **data,
            )
        staff = m.User.objects.create_user("staff", is_staff=True)
        perms = Permission.objects.filter(content_type__app_label="portal")
        staff.user_permissions.add(perms.get(codename="view_member"))
        self.client.force_login(staff)
        url = f"/admin/portal/member/{self.member.pk}/change/"
        limited = self.client.get(url)
        self.assertNotContains(limited, "12.21")
        self.assertNotContains(limited, "동의 이력")
        staff.user_permissions.add(
            perms.get(codename="view_entry"), perms.get(codename="view_consent")
        )
        detail = self.client.get(url)
        self.assertContains(detail, "USD 12.21")
        self.assertNotContains(detail, "99.98")
        self.assertContains(detail, "동의 이력")
        self.assertNotContains(detail, "영수증 이력")
        self.assertNotContains(detail, "봉사활동")
        self.client.force_login(m.User.objects.create_superuser("manager"))
        full = self.client.get(url)
        self.assertContains(full, "영수증 이력")
        self.assertContains(full, "봉사활동")

    def test_duplicate_donor_review_and_member_search(self):
        legacy = m.Donor.objects.create(name="Legacy", email=signup["email"].upper())
        for name in ("Blank one", "Blank two"):
            m.Donor.objects.create(name=name)
        self.join()
        legacy.refresh_from_db()
        self.assertIsNone(legacy.member_id)
        self.assertNotEqual(self.member.donor.pk, legacy.pk)
        self.client.force_login(m.User.objects.create_superuser("manager"))

        def results(model, **params):
            response = self.client.get(f"/admin/portal/{model}/", params)
            self.assertEqual(response.status_code, 200)
            return set(response.context["cl"].queryset.values_list("pk", flat=True))

        self.assertEqual(
            results("member", q=str(self.member).lower()), {self.member.pk}
        )
        self.assertEqual(results("member", q="Test"), {self.member.pk})
        self.assertEqual(results("donor", q=str(self.member)), {self.member.donor.pk})
        self.assertEqual(
            results("donor", duplicate_email="yes"), {legacy.pk, self.member.donor.pk}
        )
        self.assertEqual(
            results("donor", duplicate_email="yes", q=f"BU-{self.member.pk + 1:06d}"),
            set(),
        )
        self.assertNotContains(
            self.client.get("/admin/portal/donor/add/"), 'name="member"'
        )

    def test_import_exception_reasons(self):
        self.join()
        staff = m.User.objects.create_superuser("operator")
        claim = m.Claim.objects.create(
            donor=self.member.donor,
            amount="10",
            date="2026-01-01",
            method="Check",
            fund="General",
        )
        memo = f"{self.member} {claim.ref}"
        rows = [
            ("10", "Check", "", "missing"),
            ("10", "Check", "note", "format"),
            ("10", "Check", "BU-000001 unknown", "unknown"),
            ("10", "Check", f"BU-{self.member.pk + 1:06d} {claim.ref}", "member"),
            ("12", "Check", memo, "amount"),
            ("10", "Venmo", memo, "method"),
            ("10", "Check", memo, ""),
            ("10", "Check", memo, "used"),
        ]
        for index, (amount, method, text, expected) in enumerate(rows):
            data = header + f"bank,{index},2026-01-01,{amount},{method},{text}\n"
            services.ingest(staff, io.StringIO(data))
            entry = m.Entry.objects.get(external=str(index))
            self.assertEqual(entry.import_exception, expected)
            self.assertEqual(entry.claim_id, None if expected else claim.pk)
        self.client.force_login(staff)
        result = self.client.get(
            "/admin/portal/entry/",
            {"reconciliation": "unmatched", "import_exception__exact": "member"},
        )
        self.assertEqual(result.context["cl"].queryset.get().external, "3")

    def test_cannot_approve_personal_gift(self):
        self.join()
        self.user.is_superuser = True
        self.user.save()
        data = dict(date="2026-12-02", amount="5.00", method="Check")
        claim = m.Claim.objects.create(donor=self.member.donor, fund="General", **data)
        entry = m.Entry.objects.create(
            source="bank", external="own", claim=claim, **data
        )
        services.audit(m.User.objects.create_user("operator"), "add", entry)
        with self.assertRaisesMessage(ValidationError, "own donation"):
            services.confirm(self.user, m.Entry.objects.all())
        self.assertFalse(m.Entry.objects.get().confirmed)

    def test_member_giving_history(self):
        self.join()
        donor = self.member.donor
        other = m.Donor.objects.create(name="Another donor")
        data = dict(method="Check", amount="1.01")

        def report(owner):
            return m.Claim.objects.create(
                donor=owner, date="2025-12-31", fund="General", **data
            )

        pending = report(donor)
        for i in range(24):
            claim = report(other if i == 23 else donor)
            m.Entry.objects.create(
                claim=claim,
                date="2026-01-01" if i < 21 else "2025-12-31",
                confirmed=i != 22,
                source="bank",
                external=str(i),
                **data,
            )
        response = self.client.get("/dashboard?year=2026")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response.context["subtotal"], Decimal("21.21"))
        self.assertEqual(len(response.context["gifts"]), 20)
        self.assertContains(response, pending.ref)
        self.assertContains(response, "검토 중")
        self.assertNotContains(response, claim.ref)
        second = self.client.get("/dashboard?year=2026&page=2")
        self.assertEqual(len(second.context["gifts"]), 1)
        self.assertEqual(second.context["gifts"][0].external, "0")
        history = self.client.get("/dashboard")
        self.assertEqual(history.context["subtotal"], Decimal("22.22"))
        self.assertEqual(history.context["claims"].count(), 2)
        self.assertNotContains(history, claim.ref)
        self.assertEqual(self.client.get("/dashboard?year=invalid").status_code, 404)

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
        importer = admin
        with self.assertRaises(ValidationError):
            services.confirm(importer, qs)
        admin = m.User.objects.create_superuser("approver")
        services.confirm(admin, qs)
        with self.assertRaises(ValidationError):
            services.issue(importer, qs)
        services.issue(admin, qs)
        with self.assertRaises(ValidationError):
            services.issue(admin, qs)
        r = m.Receipt.objects.get()
        path = f"/receipt/{r.pk}"
        self.assertContains(self.client.get("/dashboard"), path, count=2)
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
        services.void(admin, m.Receipt.objects.all(), reason="Correction")
        self.assertEqual(self.client.get(path).status_code, 404)
        services.issue(admin, qs)
        self.assertEqual(m.Receipt.objects.count(), 2)
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get("/dashboard"), path)

    def test_admin_receipt_review(self):
        admin = m.User.objects.create_superuser("approver")
        self.client.force_login(admin)
        donor = m.Donor.objects.create(name="Example")
        ids = []
        for i in range(2):
            data = dict(amount="12.50", date="2026-12-01", method="Check")
            claim = m.Claim.objects.create(donor=donor, fund="General", **data)
            ids.append(
                m.Entry.objects.create(
                    source="bank", external=str(i), claim=claim, confirmed=True, **data
                ).pk
            )
        operator = m.User.objects.create_user("operator")
        for entry in m.Entry.objects.all():
            services.audit(operator, "add", entry)
        url = "/admin/portal/entry/"
        payload = {"action": "generate", "_selected_action": ids}
        review = self.client.post(url, payload)
        self.assertContains(review, "USD 25.00")
        self.assertFalse(m.Receipt.objects.exists())
        payload["approval"] = review.context["approval"]
        self.client.post(url, {**payload, "_selected_action": ids[:1]})
        self.client.post(url, {**payload, "approval": "invalid"})
        self.assertFalse(m.Receipt.objects.exists())
        self.assertEqual(self.client.post(url, payload).status_code, 302)
        self.assertEqual(m.Receipt.objects.get().snapshot["entry_ids"], ids)
        receipt = m.Receipt.objects.get()
        cancel_url = "/admin/portal/receipt/"
        cancel = {"action": "cancel", "_selected_action": [receipt.pk]}
        preview = self.client.post(cancel_url, cancel)
        self.assertContains(preview, "USD 25.00")
        cancel["review"] = preview.context["review"]
        self.client.post(cancel_url, {**cancel, "reason": "  "})
        self.assertFalse(m.Receipt.objects.get().void)
        self.client.post(cancel_url, {**cancel, "reason": " Correction "})
        self.assertTrue(m.Receipt.objects.get().void)
        self.assertEqual(m.Audit.objects.get(action="void").reason, "Correction")
        self.assertFalse(m.Allocation.objects.filter(active=True).exists())
        self.assertEqual(m.Entry.objects.filter(confirmed=True).count(), 2)
        self.client.post(url, payload)
        self.assertEqual(m.Receipt.objects.count(), 1)

    def test_bulk(self):
        admin = m.User.objects.create_superuser("admin")
        operator = m.User.objects.create_user("operator")
        donor = m.Donor.objects.create(name="Example")
        rng = random.Random(os.getenv("BMS_SEED", "0"))
        for i in range(101):
            data = dict(
                amount=Decimal(rng.randint(1, 100000)) / 100,
                date="2026-12-31" if i < 100 else "2027-01-01",
                method="Check",
            )
            c = m.Claim.objects.create(donor=donor, fund="General", **data)
            entry = m.Entry.objects.create(
                source="bank", external=str(i), claim=c, **data
            )
            services.audit(operator, "add", entry)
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
    def test_home_session(self):
        from playwright.sync_api import sync_playwright

        self.client.post("/signup", signup)
        self.assertEqual(self.client.post(mail.outbox[0].body).status_code, 302)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page(viewport={"width": 390, "height": 820})
            page.set_default_timeout(5000)
            page.goto(self.live_server_url)
            page.click("[data-language=ko]")
            page.click("#menu")
            page.click('.account-nav [data-portal="/signup"]')
            self.assertEqual(page.locator("html").get_attribute("lang"), "ko")
            page.click('nav a[href="/member-login"]')
            page.fill("#id_username", signup["email"])
            page.fill("#id_password", signup["password1"])
            page.locator("form[method=post] button").last.click()
            page.wait_for_url("**/dashboard")
            page.click(".languages a[lang=en]")
            page.click('nav a[href="/"]')
            self.assertEqual(page.locator("html").get_attribute("lang"), "en")
            self.assertEqual(page.locator('[href^="/signup"]').count(), 0)
            page.click("#menu")
            page.click('.account-nav [data-portal="/dashboard"]')
            page.click('nav a[href="/"]')
            page.set_viewport_size({"width": 1440, "height": 900})
            page.click("[data-language=ko]")
            page.click('#member-actions [data-portal="/profile"]')
            self.assertEqual(page.locator("html").get_attribute("lang"), "ko")
            page.click('nav a[href="/"]')
            page.click(".account-nav button")
            page.wait_for_selector('.account-nav [data-portal="/member-login"]')
            page.goto(self.live_server_url + "/dashboard")
            self.assertIn("/member-login", page.url)
            browser.close()

    def test_mobile(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            page = browser.new_page()
            page.set_default_timeout(10000)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            from django.conf import settings

            page.goto((settings.BASE.parent / "index.html").as_uri())
            page.click("[data-language=ko]")
            self.assertFalse(page.locator(".account-nav").count())
            self.assertFalse(page.locator("#member-actions a").first.is_visible())
            for width in [
                320,
                390,
                768,
                1160,
                1351,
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
                    if width >= 1351:
                        self.assertTrue(
                            page.evaluate("""() => {
                            const header = document.querySelector('.header-inner');
                            const nav = document.querySelector('#navigation');
                            return header.scrollWidth <= header.clientWidth &&
                                nav.getBoundingClientRect().right <=
                                document.querySelector('.languages').getBoundingClientRect().left;
                        }"""),
                            (width, lang),
                        )
            page.fill("#email", "test@example.org")
            page.fill("#message", "테스트")
            page.locator("#inquiry button").click()
            page.wait_for_function(
                "document.querySelector('#sent').textContent.includes('preview')"
            )
            page.goto(self.live_server_url + "/signup")
            self.assertTrue(page.locator("#id_accept").is_visible())
            for width in [320, 390, 768]:
                page.set_viewport_size({"width": width, "height": 820})
                for lang, label in [("en", "First name"), ("ko", "이름")]:
                    page.locator(f".languages a[lang={lang}]").click()
                    self.assertEqual(page.locator("html").get_attribute("lang"), lang)
                    self.assertIn(
                        label, page.locator("label[for=id_first_name]").inner_text()
                    )
                    self.assertTrue(
                        page.evaluate(
                            "document.documentElement.scrollWidth<=innerWidth"
                        )
                    )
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
                for who in [str(member), f"BU-{member.pk + 1:06d}", ""]:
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
