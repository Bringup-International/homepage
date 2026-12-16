from io import StringIO

from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import TestCase

from . import models, services


class FinanceRoles(TestCase):
    def setUp(self):
        call_command("setup_finance_roles", stdout=StringIO())

    def login_as(self, role):
        user = User.objects.create_user(role, is_staff=True)
        user.groups.add(Group.objects.get(name="BMS " + role))
        self.client.force_login(user)
        return user

    def test_grants_are_not_overwritten(self):
        call_command("setup_finance_roles", stdout=StringIO())
        group = Group.objects.get(name="BMS Finance Operator")
        group.permissions.clear()
        with self.assertRaises(CommandError):
            call_command("setup_finance_roles")
        self.assertFalse(group.permissions.exists())

    def test_operator_and_approver(self):
        models.Entry.objects.create(
            source="bank",
            external="one",
            date="2026-12-01",
            amount="20",
            method="Check",
        )
        operator = self.login_as("Finance Operator")
        self.assertEqual(self.client.get("/import").status_code, 200)
        self.assertEqual(self.client.get("/summary").status_code, 403)
        url = "/admin/portal/entry/"
        self.assertContains(self.client.get(url), "Import CSV")
        self.assertNotContains(self.client.get(url), "Confirm selected payments")
        with self.assertRaises(PermissionDenied):
            services.confirm(operator, models.Entry.objects.all())
        with self.assertRaises(PermissionDenied):
            services.issue(operator, models.Entry.objects.all())
        approver = self.login_as("Finance Approver")
        self.assertContains(self.client.get(url), "Confirm selected payments")
        self.assertContains(self.client.get(url), "Review PDF drafts")
        self.assertEqual(self.client.get("/import").status_code, 403)
        with self.assertRaises(PermissionDenied):
            services.void(approver, models.Receipt.objects.all(), reason="test")
        cancel = self.login_as("Receipt Cancellation")
        self.assertTrue(cancel.has_perm("portal.void_receipt"))
        self.assertFalse(cancel.has_perm("portal.issue_receipt"))

    def test_manual_match_audit_and_stale_form(self):
        operator = self.login_as("Finance Operator")
        donor = models.Donor.objects.create(name="Example")
        data = dict(date="2026-01-11", method="Check", amount="20.00")
        first, second = [
            models.Claim.objects.create(donor=donor, fund="General", **data)
            for _ in range(2)
        ]
        add = "/admin/portal/entry/add/"
        payload = dict(source="bank", external="1", claim=first.pk, **data)
        self.assertContains(self.client.post(add, payload), "연결 사유를 입력하세요")
        self.assertFalse(models.Entry.objects.exists())
        payload["explanation"] = "Check reviewed"
        self.assertEqual(self.client.post(add, payload).status_code, 302)
        entry = models.Entry.objects.get()
        self.assertEqual(
            models.Audit.objects.get().reason, f"Claim - -> {first.pk} | Check reviewed"
        )
        url = f"/admin/portal/entry/{entry.pk}/change/"

        def prior():
            return self.client.get(url).context["adminform"].form["prior"].value()

        change = dict(prior=prior(), claim=second.pk, explanation="Corrected reference")
        self.assertEqual(self.client.post(url, change).status_code, 302)
        self.assertContains(self.client.post(url, {**change, "claim": ""}), "새로고침")
        self.assertEqual(models.Entry.objects.get().claim_id, second.pk)
        self.assertEqual(
            models.Audit.objects.get(action="edit").reason,
            f"Claim {first.pk} -> {second.pk} | Corrected reference",
        )
        unlink = dict(prior=prior(), claim="", explanation="  ")
        self.assertContains(self.client.post(url, unlink), "연결 사유를 입력하세요")
        unlink["explanation"] = "Requires clarification"
        self.assertEqual(self.client.post(url, unlink).status_code, 302)
        self.assertIsNone(models.Entry.objects.get().claim_id)
        self.assertEqual(models.Audit.objects.filter(actor=operator).count(), 3)
        self.login_as("Finance Approver")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, change).status_code, 403)

    def test_independent_review_checks_whole_batch(self):
        operator = self.login_as("Finance Operator")
        reviewer = self.login_as("Finance Approver")
        reviewer.groups.add(Group.objects.get(name="BMS Finance Operator"))
        donor = models.Donor.objects.create(name="Sample")
        data = dict(date="2026-01-10", method="Check", amount="10.01")
        entries = models.Entry.objects.all()
        for i in range(2):
            claim = models.Claim.objects.create(donor=donor, fund="General", **data)
            entry = models.Entry.objects.create(
                source="bank", external=str(i), claim=claim, **data
            )
            if not i:
                services.audit(operator, "add", entry)
        with self.assertRaisesMessage(ValidationError, "Missing transaction"):
            services.confirm(reviewer, entries)
        services.audit(operator, "import", entry)
        services.audit(reviewer, "edit", entry)
        with self.assertRaisesMessage(ValidationError, "independent reviewer"):
            services.confirm(reviewer, entries)
        self.assertFalse(entries.filter(confirmed=True).exists())
        self.assertFalse(models.Audit.objects.filter(action="confirmed").exists())
        independent = User.objects.create_superuser("independent")
        services.confirm(independent, entries)
        self.assertEqual(entries.filter(confirmed=True).count(), 2)
        with self.assertRaises(ValidationError):
            services.receipt_plan(reviewer, entries)

    def test_summary_without_ledger_access(self):
        self.login_as("Summary Reviewer")
        self.assertEqual(self.client.get("/summary").status_code, 200)
        for path in ("entry", "donor", "receipt", "audit"):
            self.assertEqual(self.client.get(f"/admin/portal/{path}/").status_code, 403)

    def test_period_summary(self):
        self.login_as("Summary Reviewer")
        donor = models.Donor.objects.create(name="Private Name")
        for i, (date, amount, confirmed) in enumerate(
            [
                ("2025-12-30", "9.99", True),
                ("2025-12-31", "0.10", True),
                ("2025-12-31", "0.20", True),
                ("2026-01-01", "1.23", True),
                ("2026-01-01", "2.50", False),
                ("2026-01-02", "8.88", True),
            ]
        ):
            data = dict(date=date, amount=amount, method="Check")
            claim = models.Claim.objects.create(donor=donor, fund="General", **data)
            models.Entry.objects.create(
                source="bank", external=str(i), claim=claim, confirmed=confirmed, **data
            )
        period = {"start": "2025-12-31", "end": "2026-01-01"}
        report = self.client.get("/reports", period)
        self.assertContains(report, "USD 1.53")
        self.assertEqual(report.context["count"], 3)
        self.assertNotContains(report, donor.name)
        csv = self.client.get("/summary", period)
        self.assertIn("no-store", csv["Cache-Control"])
        self.assertEqual(
            csv.content.decode().splitlines(),
            [
                "year,fund,method,USD",
                "2025,General,Check,0.30",
                "2026,General,Check,1.23",
            ],
        )
        self.assertContains(self.client.get("/reports?start=2027-01-01"), "USD 0.00")

    def test_invalid_period_and_access(self):
        self.login_as("Finance Operator")
        self.assertEqual(self.client.get("/reports").status_code, 403)
        self.login_as("Summary Reviewer")
        for url in ("/summary", "/reports"):
            for query in ("start=invalid", "start=2026-01-01&end=2025-01-01"):
                self.assertEqual(self.client.get(f"{url}?{query}").status_code, 400)
