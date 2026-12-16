import base64
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.core.mail import EmailMessage
from . import models as m, workspace as w

STAFF = "staff@example.org"


class Local(TestCase):
    def test_calendar(self):
        from datetime import datetime, timezone
        from urllib.parse import parse_qs, urlsplit
        from .templatetags.member_ui import calendar_link

        event = m.Event(
            name="행사 & Music",
            starts=datetime(2026, 12, 31, 23, 30, tzinfo=timezone.utc),
        )
        fields = parse_qs(urlsplit(calendar_link(event)).query)
        self.assertEqual(fields["text"], [event.name])
        self.assertEqual(fields["dates"], ["20261231T233000Z/20270101T003000Z"])
        self.assertEqual(set(fields), {"dates", "text", "action"})

    def test_offline(self):
        self.assertNotContains(self.client.get("/member-login"), "/workspace/start")
        self.assertContains(self.client.get("/admin/login/"), "id_password")
        self.assertEqual(self.client.post("/workspace/start").status_code, 404)


@override_settings(
    WORKSPACE_DOMAIN="example.org",
    GOOGLE_CLIENT_ID="client",
    GOOGLE_CLIENT_SECRET="fake",
    WORKSPACE_STAFF={"123": STAFF},
    AUTHENTICATION_BACKENDS=["portal.workspace.MemberBackend", w.STAFF_BACKEND],
    SHEETS_CREDENTIALS="fake",
)
class Workspace(TestCase):
    def setUp(self):
        self.staff = m.User.objects.create_superuser(STAFF, STAFF, "local-test")
        self.claims = dict(
            email=STAFF, sub="123", hd="example.org", email_verified=True
        )

    def begin(self):
        self.assertEqual(self.client.post("/workspace/start").status_code, 302)
        state, nonce, *_ = self.client.session["workspace_flow"]
        self.claims["nonce"] = nonce
        return {"code": "test", "state": state}

    def test_staff_only(self):
        self.assertContains(self.client.get("/admin/login/"), "/workspace/start")
        self.assertNotContains(self.client.get("/admin/login/"), "id_password")
        self.assertFalse(self.client.login(username=STAFF, password="local-test"))
        m.User.objects.create_user("member", "member@example.org", "example")
        self.assertTrue(self.client.login(username="member", password="example"))

    @patch("portal.workspace.requests.post")
    @patch("portal.workspace.verify_oauth2_token")
    def test_identity(self, verify, post):
        post.return_value.json.return_value = {"id_token": "fixture"}
        for wrong in [
            dict(hd="other.org"),
            dict(sub="other"),
            dict(nonce="wrong"),
            dict(email_verified=False),
            dict(email="other@example.org"),
        ]:
            query = self.begin()
            verify.return_value = self.claims | wrong
            self.assertEqual(
                self.client.get("/workspace/callback", query).status_code, 403
            )
        query = self.begin()
        verify.return_value = self.claims
        self.assertRedirects(self.client.get("/workspace/callback", query), "/admin/")
        self.assertContains(self.client.get("/"), 'data-portal="/admin/"')
        self.assertEqual(self.client.get("/workspace/callback", query).status_code, 403)
        self.assertTrue(m.Audit.objects.filter(action="workspace_login").exists())

    @patch("portal.workspace.requests.post")
    def test_state(self, post):
        self.begin()
        self.assertEqual(
            self.client.get("/workspace/callback?state=no&code=1").status_code, 403
        )
        post.assert_not_called()

    @patch("portal.workspace.publish")
    def test_sheets(self, publish):
        url = "/reports/sheets?start=2025-01-01"
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(self.staff, backend=w.STAFF_BACKEND)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 400)
        publish.assert_not_called()
        for i, day in enumerate(["2024-01-01", "2025-01-02", "2025-01-03"]):
            m.Entry.objects.create(
                date=day,
                source="test",
                external=str(i),
                amount="12.50",
                method="Check",
                memo="PRIVATE",
                confirmed=i != 2,
            )
        publish.return_value = {"spreadsheetId": "sheet"}
        self.assertContains(self.client.get("/reports"), "Google Sheets")
        self.assertEqual(self.client.post(url).status_code, 302)
        payload = publish.call_args.args[2]
        self.assertNotIn("PRIVATE", str(payload))
        data = payload["sheets"][0]["data"][0]["rowData"]
        self.assertEqual(len(data), 2)
        self.assertEqual(
            data[1]["values"][3]["userEnteredValue"], {"numberValue": 12.5}
        )
        publish.side_effect = OSError()
        self.assertEqual(self.client.post(url).status_code, 503)

    @override_settings(EMAIL_BACKEND="portal.workspace.GmailBackend")
    @patch("portal.workspace.publish")
    def test_mail(self, publish):
        publish.return_value = {"id": "test"}
        mail = EmailMessage("Hello", "Text", to=["recipient@example.org"])
        self.assertEqual(mail.send(), 1)
        self.assertIn(
            b"recipient@example.org",
            base64.urlsafe_b64decode(publish.call_args.args[2]["raw"]),
        )
        publish.side_effect = OSError()
        with self.assertRaises(OSError):
            mail.send()
        retry = EmailMessage("Retry", "Text", to=["recipient@example.org"])
        self.assertEqual(retry.send(fail_silently=True), 0)

    @patch("portal.workspace.requests.post")
    @patch("portal.workspace.Credentials.from_authorized_user_file")
    def test_drive_scope(self, load, post):
        load.return_value.token = "fixture"
        post.return_value.json.return_value = {"spreadsheetId": "abc"}
        self.assertEqual(w.spreadsheet([(2026, "=test", "Check", "10.00")], {}), "abc")
        load.assert_called_once_with("fake", scopes=[w.SCOPES["sheets"]])
        load.return_value.refresh.assert_called_once()
        args = post.call_args.kwargs
        self.assertEqual(args["headers"]["Authorization"], "Bearer fixture")
        self.assertNotIn("formulaValue", str(args["json"]))
