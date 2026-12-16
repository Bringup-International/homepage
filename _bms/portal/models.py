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
    class ExceptionReason(m.TextChoices):
        MISSING = "missing", "메모 누락"
        FORMAT = "format", "회원번호·참조코드 형식 확인"
        UNKNOWN = "unknown", "신고 참조코드 미확인"
        MEMBER = "member", "회원번호 불일치"
        AMOUNT = "amount", "금액 불일치"
        METHOD = "method", "입금 방식 불일치"
        USED = "used", "이미 연결된 신고"
        MULTIPLE = "multiple", "동일 신고에 여러 거래"

    import_exception = m.CharField(
        "가져올 때 예외 사유",
        max_length=12,
        choices=ExceptionReason.choices,
        default="",
        blank=True,
        editable=False,
    )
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
        permissions = [
            ("confirm_entry", "Confirm bank reconciliation"),
            ("export_summary", "Export aggregate financial summary"),
        ]

    def candidate(self):
        return self.match_result()[0]

    def match_result(self):
        reason = self.ExceptionReason
        parts = self.memo.split()
        if not parts:
            return None, reason.MISSING
        if len(parts) != 2:
            return None, reason.FORMAT
        c = (
            Claim.objects.select_related("donor__member", "entry")
            .filter(ref=parts[1])
            .first()
        )
        if not c:
            return None, reason.UNKNOWN
        if not c.donor.member or str(c.donor.member) != parts[0]:
            return None, reason.MEMBER
        if c.amount != self.amount:
            return None, reason.AMOUNT
        if c.method != self.method:
            return None, reason.METHOD
        if hasattr(c, "entry"):
            return None, reason.USED
        return c, ""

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
        permissions = [
            ("issue_receipt", "Approve and issue receipts"),
            ("void_receipt", "Void receipts with a recorded reason"),
        ]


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
    reason = m.CharField(max_length=300, blank=True, default="")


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
