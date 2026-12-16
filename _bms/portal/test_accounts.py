from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase

from . import models as m
from .views import record


class AccountTests(TestCase):
    password = "Local-pass-483!"
    address = "member@example.org"

    def setUp(self):
        cache.clear()
        self.user = m.User.objects.create_user(
            self.address, self.address, self.password
        )
        self.profile = m.Profile.objects.create(
            user=self.user,
            kind="Individual",
            news=True,
            recognition=True,
            phone="+12025550101",
            street="Test",
            city="Test",
            region="WA",
            postal="98101",
        )
        self.member = m.Member.objects.create(profile=self.profile)
        self.donor = m.Donor.objects.create(
            member=self.member, name="Demo", email=self.address
        )
        record(self.profile, "signup")
        self.client.force_login(self.user)

    def test_switch_language(self):
        self.assertContains(self.client.get("/dashboard"), "Edit profile")
        response = self.client.get("/dashboard?lang=ko&page=1")
        self.assertContains(response, "회원 정보 수정")
        self.assertContains(response, "lang=en&amp;page=1")
        self.assertContains(self.client.get("/account/password"), "현재 비밀번호")
        self.assertContains(self.client.get("/profile?lang=en"), "Account settings")
        for path, label in [
            ("dashboard", "Confirmed gifts"),
            ("account/email", "New email address"),
            ("account/withdraw", "Close account"),
            ("account/name", "First name"),
            ("account/password", "Current password"),
            ("signup", "Member information"),
            ("member-login", "Sign in"),
        ]:
            page = self.client.get("/" + path)
            self.assertContains(page, label)
            self.assertContains(page, '<html lang="en">')
            self.assertNotContains(page, "회원 탈퇴")
        self.assertEqual(self.client.get("/profile?lang=xx")["Content-Language"], "en")

    def test_language_across_sign_in_and_profile_save(self):
        browser = Client()
        self.assertContains(browser.get("/member-login?lang=en"), "Sign in")
        result = browser.post(
            "/member-login",
            {"username": self.address, "password": self.password},
            follow=True,
        )
        self.assertContains(result, "Confirmed gifts")
        browser.get("/profile?lang=ko")
        fields = dict(
            kind="Individual",
            phone=self.profile.phone,
            street="Test",
            city="Seattle",
            region="WA",
            postal="98101",
            country="US",
            language="ko",
            news="on",
            recognition="on",
        )
        result = browser.post("/profile", fields, follow=True)
        self.assertContains(result, "입금 확인 내역")
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.language, "ko")
        self.assertEqual(self.profile.city, "Seattle")
        second = Client()
        second.force_login(self.user)
        self.assertContains(second.get("/profile"), "계정 관리")
        browser.get("/dashboard?lang=en")
        self.assertContains(browser.get("/profile"), "Account settings")
        self.assertContains(second.get("/profile"), "계정 관리")

    def test_language_on_validation_errors(self):
        for lang, label in (("ko", "기부일"), ("en", "Date")):
            self.client.get("/dashboard?lang=" + lang)
            page = self.client.post("/dashboard", {"amount": "-1"})
            self.assertContains(page, label)
            self.assertContains(page, "errorlist")
            self.assertFalse(m.Claim.objects.exists())
            self.assertContains(
                self.client.get("/profile"),
                "연락처" if lang == "ko" else "Contact and preferences",
            )

    def test_email_code_attempt_limit(self):
        code = self.start_email()
        wrong = "00000000" if code != "00000000" else "11111111"
        for _ in range(5):
            self.assertEqual(
                self.client.post("/account/verify", {"code": wrong}).status_code, 200
            )
        self.assertRedirects(
            self.client.post("/account/verify", {"code": code}), "/account/email"
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, self.address)

    def test_name_and_profile(self):
        self.client.get("/profile?lang=ko")
        self.assertContains(self.client.get("/dashboard"), "회원 정보 수정")
        for action in ["name", "email", "password", "withdraw"]:
            self.assertContains(self.client.get("/profile"), f"/account/{action}")
            self.assertEqual(self.client.get(f"/account/{action}").status_code, 200)
        self.client.post("/account/name", {"first_name": "Jane", "last_name": "Kim"})
        self.donor.refresh_from_db()
        self.assertEqual(self.donor.name, "Jane Kim")

    def start_email(self):
        response = self.client.post(
            "/account/email", {"email": "New@example.org", "password": self.password}
        )
        self.assertRedirects(response, "/account/verify")
        self.assertEqual(mail.outbox[-1].to, ["new@example.org"])
        return mail.outbox[-1].body

    def test_email(self):
        self.client.post(
            "/account/email", {"email": "new@example.org", "password": "wrong"}
        )
        self.assertFalse(mail.outbox)
        code = self.start_email()
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, self.address)
        other = Client()
        other.force_login(self.user)
        self.assertRedirects(
            other.post("/account/verify", {"code": code}), "/account/email"
        )
        self.assertRedirects(
            self.client.post("/account/verify", {"code": code}), "/profile"
        )
        self.donor.refresh_from_db()
        self.assertEqual(self.donor.email, "new@example.org")
        self.assertRedirects(
            self.client.post("/account/verify", {"code": code}), "/account/email"
        )
        self.client.logout()
        self.assertRedirects(
            self.client.post(
                "/member-login",
                {"username": "NEW@example.org", "password": self.password},
            ),
            "/dashboard",
        )

    def test_email_expiry_and_duplicate(self):
        code = self.start_email()
        with patch("portal.accounts.time.time", return_value=4102444800):
            self.assertEqual(
                self.client.post("/account/verify", {"code": code}).status_code, 302
            )
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, self.address)
        m.User.objects.create_user("used@example.org")
        self.client.post(
            "/account/email", {"email": "USED@example.org", "password": self.password}
        )
        self.assertEqual(len(mail.outbox), 1)

    def test_password_sessions(self):
        other = Client()
        other.force_login(self.user)
        new = "Change-Local-18!"
        self.assertRedirects(
            self.client.post(
                "/account/password",
                {
                    "old_password": self.password,
                    "new_password1": new,
                    "new_password2": new,
                },
            ),
            "/profile",
        )
        self.assertEqual(other.get("/dashboard").status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new))

    def test_withdraw(self):
        receipt = m.Receipt.objects.create(
            donor=self.donor, snapshot={"name": "Demo"}, document=b"sample"
        )
        for data in [
            {"password": self.password},
            {"password": "incorrect", "agree": "on"},
        ]:
            self.assertEqual(
                self.client.post("/account/withdraw", data).status_code, 200
            )
        self.assertRedirects(
            self.client.post(
                "/account/withdraw", {"password": self.password, "agree": "on"}
            ),
            "/member-login",
        )
        self.user.refresh_from_db()
        self.profile.refresh_from_db()
        self.assertFalse(
            self.user.is_active or self.profile.news or self.profile.recognition
        )
        self.assertEqual(m.Receipt.objects.get().document, receipt.document)
        self.assertEqual(m.Member.objects.get().pk, self.member.pk)
        self.assertEqual(self.client.get("/dashboard").status_code, 302)
        self.assertFalse(
            self.client.login(username=self.address, password=self.password)
        )
