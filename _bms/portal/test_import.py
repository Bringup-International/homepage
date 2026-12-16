from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from .models import Audit, Entry, User


class ImportReview(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("operator"))

    def preview(self):
        row = b"bank,1,2026-01-01,10.50,Zelle,\n"
        data = b"source,external,date,amount,method,memo\n" + row * 2
        response = self.client.post(
            "/import", {"file": SimpleUploadedFile("a.csv", data)}
        )
        self.assertEqual(response.context["plan"]["duplicates"], 1)
        self.assertEqual(response.context["plan"]["unmatched"], 1)
        self.assertContains(response, "메모 누락 · 1건")
        self.assertFalse(Entry.objects.exists())
        self.assertFalse(Audit.objects.exists())
        return {"preview": response.context["preview"]}

    def test_owner_and_replay(self):
        token = self.preview()
        self.client.force_login(User.objects.create_superuser("other"))
        self.assertEqual(self.client.post("/import", token).status_code, 409)
        self.client.force_login(User.objects.get(username="operator"))
        self.assertEqual(self.client.post("/import", token).status_code, 302)
        self.assertEqual(self.client.post("/import", token).status_code, 409)
        self.assertFalse(Entry.objects.get().confirmed)
        self.assertEqual(Audit.objects.count(), 1)

    def test_stale(self):
        first, second = self.preview(), self.preview()
        self.assertEqual(self.client.post("/import", first).status_code, 302)
        self.assertEqual(self.client.post("/import", second).status_code, 409)
        self.assertEqual(Entry.objects.count(), 1)
