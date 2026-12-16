import re

from django import forms
from django.contrib import admin, messages
from django.db.models import Exists, OuterRef
from django.db.models.functions import Lower, Trim
from django.core import signing
from django.shortcuts import render
from django.core.exceptions import ValidationError
from django.utils.html import format_html
from . import models as m, services

admin.site.site_header = "BRINGUP · Operations"


class ReadOnly(admin.ModelAdmin):
    def has_delete_permission(self, *args):
        return False

    def has_change_permission(self, *args):
        return False

    def has_add_permission(self, *args):
        return False


class Append(ReadOnly):
    def has_add_permission(self, request):
        return request.user.has_perm("portal.add_" + self.model._meta.model_name)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        services.audit(request.user, "edit" if change else "add", obj)


class ReconciliationFilter(admin.SimpleListFilter):
    title = "Reconciliation · 대사 상태"
    parameter_name = "reconciliation"
    states = {
        "unmatched": ("수동 대조 필요", dict(confirmed=False, claim__isnull=True)),
        "pending": (
            "연결 완료 · 확정 대기",
            dict(confirmed=False, claim__isnull=False),
        ),
        "confirmed": ("입금 확정", dict(confirmed=True)),
    }

    def lookups(self, request, model_admin):
        return [(key, label) for key, (label, _) in self.states.items()]

    def queryset(self, request, queryset):
        if self.value() in self.states:
            return queryset.filter(**self.states[self.value()][1])
        return queryset


class LedgerForm(forms.ModelForm):
    prior = forms.CharField(required=False, widget=forms.HiddenInput)
    explanation = forms.CharField(
        label="신고 연결 사유",
        required=False,
        max_length=220,
        help_text="신고 연결·변경·해제 시 근거를 입력하세요. 개인정보는 제외하세요.",
    )

    class Meta:
        model = m.Entry
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.previous = self.instance.claim_id
        if self.instance.pk:
            self.initial["prior"] = signing.dumps(
                [self.instance.pk, self.previous], salt="ledger-link"
            )

    def clean(self):
        data = super().clean()
        if self.instance.pk:
            try:
                expected = signing.loads(data.get("prior", ""), salt="ledger-link")
            except signing.BadSignature:
                expected = None
            if expected != [self.instance.pk, self.previous]:
                raise ValidationError(
                    "신고 연결 정보가 변경되었습니다. 새로고침 후 다시 검토하세요."
                )
        if "claim" in data:
            current = getattr(data["claim"], "pk", None)
            if current != self.previous and not data.get("explanation"):
                self.add_error("explanation", "연결 사유를 입력하세요.")
            elif self.instance.pk and current == self.previous:
                raise ValidationError("변경된 신고 연결이 없습니다.")
        return data


@admin.register(m.Entry)
class Ledger(Append):
    form = LedgerForm

    def save_model(self, request, obj, form, change):
        # Django wraps the admin change form and its audit write in one transaction.
        obj.save()
        reason = ""
        if form.previous != obj.claim_id:
            reason = f"Claim {form.previous or '-'} -> {obj.claim_id or '-'} | {form.cleaned_data['explanation']}"
        services.audit(request.user, "edit" if change else "add", obj, reason=reason)

    list_display = [
        "external",
        "source",
        "date",
        "amount",
        "method",
        "claim",
        "confirmed",
        "import_exception",
    ]
    list_filter = [ReconciliationFilter, "import_exception", "source", "method", "date"]
    search_fields = ["source", "external", "memo", "claim__ref"]
    actions = ["verify", "generate"]

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("portal.change_entry") and (
            not obj or not obj.confirmed
        )

    def get_readonly_fields(self, request, obj=None):
        return ["source", "external", "date", "amount", "method", "memo"] if obj else []

    def run(self, request, queryset, fn):
        try:
            fn(request.user, queryset)
        except ValidationError as e:
            self.message_user(request, " ".join(e.messages), messages.ERROR)

    def has_confirm_permission(self, request):
        return request.user.has_perm("portal.confirm_entry")

    @admin.action(description="Confirm selected payments", permissions=["confirm"])
    def verify(self, request, queryset):
        self.run(request, queryset, services.confirm)

    def has_issue_permission(self, request):
        return request.user.has_perm("portal.issue_receipt")

    @admin.action(
        description="Review PDF drafts by donor and year", permissions=["issue"]
    )
    def generate(self, request, queryset):
        signer = signing.TimestampSigner(salt=f"receipt-review:{request.user.pk}")
        try:
            if "approval" in request.POST:
                expected = signer.unsign(request.POST["approval"], max_age=600)
                count = services.issue(request.user, queryset, expected=expected)
                self.message_user(request, f"{count} test PDF(s) created.")
                return
            batch = services.receipt_plan(request.user, queryset)
            return render(
                request,
                "admin/receipt_review.html",
                {
                    **self.admin_site.each_context(request),
                    "title": "영수증 검토 · Test PDFs",
                    "batch": batch,
                    "approval": signer.sign(services.review_digest(batch)),
                },
            )
        except signing.BadSignature:
            self.message_user(
                request, "Invalid or expired review. Review again.", messages.ERROR
            )
        except ValidationError as exc:
            self.message_user(request, " ".join(exc.messages), messages.ERROR)


@admin.register(m.Receipt)
class Documents(ReadOnly):
    list_display = ["id", "created", "donor", "void", "download"]
    actions = ["cancel"]

    def download(self, obj):
        if obj.void:
            return "취소됨"
        return format_html('<a href="/receipt/{}">PDF</a>', obj.pk)

    def has_void_permission(self, request):
        return request.user.has_perm("portal.void_receipt")

    @admin.action(description="Review receipt cancellation", permissions=["void"])
    def cancel(self, request, queryset):
        signer = signing.TimestampSigner(salt=f"receipt-void:{request.user.pk}")
        try:
            if "review" in request.POST:
                ids = signer.unsign_object(request.POST["review"], max_age=600)
                count = services.void(
                    request.user,
                    queryset,
                    reason=request.POST.get("reason", ""),
                    expected=ids,
                )
                self.message_user(request, f"{count} receipt(s) voided.")
                return
            rows = list(queryset.order_by("pk").defer("document"))
            if not rows or any(r.void for r in rows):
                raise ValidationError("Select active receipts only.")
            return render(
                request,
                "admin/receipt_void.html",
                {
                    **self.admin_site.each_context(request),
                    "title": "영수증 취소 검토",
                    "rows": rows,
                    "review": signer.sign_object([r.pk for r in rows]),
                },
            )
        except signing.BadSignature:
            self.message_user(request, "Invalid or expired review.", messages.ERROR)
        except ValidationError as exc:
            self.message_user(request, " ".join(exc.messages), messages.ERROR)


class MemberNumberSearch:
    member_key = "pk"
    search_help_text = "회원번호 예시 BU-000001"

    def get_search_results(self, request, queryset, search_term):
        match = re.fullmatch(r"BU-([0-9]{6,19})", search_term.strip(), re.I)
        if match:
            return queryset.filter(**{self.member_key: int(match[1])}), False
        return super().get_search_results(request, queryset, search_term)


class DuplicateEmailFilter(admin.SimpleListFilter):
    title = "후원자 중복 검토"
    parameter_name = "duplicate_email"

    def lookups(self, request, model_admin):
        return [("yes", "동일 이메일 후보")]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(shared_email=True)
        return queryset


@admin.register(m.Donor)
class Donors(MemberNumberSearch, Append):
    member_key = "member_id"
    search_fields = ["name", "email"]
    list_display = ["id", "name", "member", "email", "duplicate"]
    list_filter = [DuplicateEmailFilter]
    list_select_related = ["member"]
    readonly_fields = ["member"]

    def get_queryset(self, request):
        others = (
            m.Donor.objects.annotate(normalized=Lower(Trim("email")))
            .exclude(normalized="")
            .exclude(pk=OuterRef("pk"))
            .filter(normalized=Lower(Trim(OuterRef("email"))))
        )
        return super().get_queryset(request).annotate(shared_email=Exists(others))

    @admin.display(description="중복 검토", ordering="shared_email")
    def duplicate(self, obj):
        return "동일 이메일 · 본인 확인 필요" if obj.shared_email else "—"


@admin.register(m.Claim)
class Reports(Append):
    list_display = ["ref", "donor", "amount", "date", "method", "fund"]
    search_fields = ["ref", "donor__name"]


@admin.register(m.Audit)
class Logs(ReadOnly):
    list_display = ["at", "action", "target", "actor", "reason"]
    list_filter = ["action"]
    search_fields = ["target", "actor__username", "action"]
    date_hierarchy = "at"
    ordering = ["-at", "-pk"]
    list_select_related = ["actor"]


@admin.register(m.Member)
class Members(MemberNumberSearch, ReadOnly):
    change_form_template = "admin/member_history.html"
    list_display = ["__str__", "profile", "joined"]
    list_select_related = ["profile__user"]
    search_fields = [
        "=id",
        "profile__user__email",
        "profile__phone",
        "profile__user__first_name",
        "profile__user__last_name",
    ]

    def render_change_form(
        self, request, context, add=False, change=False, form_url="", obj=None
    ):
        if obj is not None:
            allowed = request.user.has_perm
            if allowed("portal.view_consent"):
                context["consents"] = obj.profile.consent_set.order_by("-pk")[:10]
            if allowed("portal.view_entry"):
                context["payments"] = (
                    m.Entry.objects.filter(claim__donor__member=obj, confirmed=True)
                    .select_related("claim")
                    .order_by("-date", "-pk")[:10]
                )
            if allowed("portal.view_receipt"):
                context["documents"] = (
                    m.Receipt.objects.filter(donor__member=obj)
                    .defer("document")
                    .order_by("-pk")[:10]
                )
            if allowed("portal.view_volunteer"):
                context["participation"] = obj.volunteer_set.select_related(
                    "event"
                ).order_by("-event__starts", "-pk")[:10]
        return super().render_change_form(request, context, add, change, form_url, obj)


admin.site.register([m.Profile, m.Consent], ReadOnly)
admin.site.register(m.Event)


@admin.register(m.Volunteer)
class Hours(admin.ModelAdmin):
    list_display = ["member", "event", "minutes"]
    readonly_fields = ["member", "event"]

    def has_add_permission(self, request):
        return False
