import secrets
from django.db import models as m
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, RegexValidator
from decimal import Decimal


def reference():
    return "G-" + secrets.token_hex(6).upper()


def money():
    return m.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal(".01"))]
    )


methods = [(x, x) for x in ("Zelle", "Check", "Venmo", "Cash", "Card", "ACH", "PayPal")]
funds = [(x, x) for x in ("General", "Relief", "Development", "Exchange")]


class Profile(m.Model):
    user = m.OneToOneField(User, on_delete=m.PROTECT)
    kind = m.CharField(
        max_length=20,
        choices=[(x, x) for x in ["Individual", "Household", "Organization"]],
    )
    organization = m.CharField(max_length=120, blank=True)
    phone = m.CharField(
        max_length=16,
        validators=[
            RegexValidator(
                r"^\+[1-9]\d{7,14}\Z", "Include country code, e.g. +12025550101"
            )
        ],
    )
    street = m.CharField(max_length=150)
    city = m.CharField(max_length=80)
    region = m.CharField(max_length=80, blank=True)
    postal = m.CharField(max_length=20, blank=True)
    country = m.CharField(
        max_length=2, default="US", validators=[RegexValidator("^[A-Z]{2}$")]
    )
    language = m.CharField(
        max_length=2, choices=[("en", "English"), ("ko", "한국어")], default="en"
    )
    news = m.BooleanField(default=False)
    recognition = m.BooleanField(default=False)

    def __str__(self):
        return self.user.get_full_name()

    def clean(self):
        from django.core.exceptions import ValidationError
        import re

        if self.kind == "Organization" and not self.organization.strip():
            raise ValidationError("Provide organization name")
        if self.country in ["US", "CA"] and not self.region.strip():
            raise ValidationError("Region required")
        if self.country == "US" and not re.fullmatch(
            r"[0-9]{5}(-[0-9]{4})?", self.postal
        ):
            raise ValidationError("Invalid ZIP")
        if self.country in ["CA", "KR", "GB"] and not self.postal.strip():
            raise ValidationError("Postal code required")


class Consent(m.Model):
    profile = m.ForeignKey(Profile, on_delete=m.PROTECT)
    recorded = m.DateTimeField(auto_now_add=True)
    snapshot = m.JSONField()


class Member(m.Model):
    profile = m.OneToOneField(Profile, on_delete=m.PROTECT)
    joined = m.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"BU-{self.pk:06d}"


class Donor(m.Model):
    member = m.OneToOneField(Member, null=True, blank=True, on_delete=m.PROTECT)
    name = m.CharField(max_length=160)
    email = m.EmailField(blank=True)

    def __str__(self):
        return f"{self.pk} · {self.name}"


class Claim(m.Model):
    donor = m.ForeignKey(Donor, on_delete=m.PROTECT)
    ref = m.CharField(max_length=14, unique=True, default=reference, editable=False)
    date = m.DateField()
    amount = money()
    method = m.CharField(max_length=10, choices=methods)
    fund = m.CharField(max_length=20, choices=funds)

    def __str__(self):
        return self.ref


class Entry(m.Model):
    source = m.CharField(max_length=60)
    external = m.CharField(max_length=100)
    date = m.DateField()
    amount = money()
    method = m.CharField(max_length=10, choices=methods)
    memo = m.CharField(max_length=150, blank=True)
    claim = m.OneToOneField(Claim, null=True, blank=True, on_delete=m.PROTECT)
    confirmed = m.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["source", "external"], name="source_transaction")
        ]
        permissions = [("confirm_entry", "Confirm bank reconciliation")]

    def candidate(self):
        parts = self.memo.split()
        if len(parts) != 2:
            return None
        c = Claim.objects.filter(
            ref=parts[1], amount=self.amount, method=self.method, entry=None
        ).first()
        if c and c.donor.member and str(c.donor.member) == parts[0]:
            return c

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.claim and (
            self.claim.amount != self.amount or self.claim.method != self.method
        ):
            raise ValidationError("Claim mismatch")

    def __str__(self):
        return f"{self.source} / {self.external}"


class Receipt(m.Model):
    donor = m.ForeignKey(Donor, on_delete=m.PROTECT)
    created = m.DateTimeField(auto_now_add=True)
    snapshot = m.JSONField()
    document = m.BinaryField()
    void = m.BooleanField(default=False)

    class Meta:
        permissions = [("issue_receipt", "Approve and issue receipts")]


class Allocation(m.Model):
    receipt = m.ForeignKey(Receipt, on_delete=m.PROTECT)
    entry = m.ForeignKey(Entry, on_delete=m.PROTECT)
    active = m.BooleanField(default=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["entry"], condition=m.Q(active=True), name="one_live_receipt"
            )
        ]


class Audit(m.Model):
    actor = m.ForeignKey(User, on_delete=m.PROTECT)
    at = m.DateTimeField(auto_now_add=True)
    action = m.CharField(max_length=100)
    target = m.CharField(max_length=120)


class Event(m.Model):
    name = m.CharField(max_length=120)
    starts = m.DateTimeField()
    program = m.CharField(max_length=20, choices=funds)

    def __str__(self):
        return self.name


class Volunteer(m.Model):
    event = m.ForeignKey(Event, on_delete=m.PROTECT)
    member = m.ForeignKey(Member, on_delete=m.PROTECT)
    minutes = m.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["event", "member"], name="one_signup")
        ]
