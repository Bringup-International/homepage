import hashlib
import io
import secrets
from decimal import Decimal
from urllib.parse import urlencode
from django.views.decorators.cache import never_cache
from django.middleware.csrf import get_token
from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.auth import views as auth
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.tokens import default_token_generator as tokens
from django.core.cache import cache
from django.core.mail import EmailMessage
from django.core.exceptions import ValidationError
from django.db import transaction, IntegrityError
from django.core.paginator import Paginator
from django.db.models import OuterRef, Subquery
from django.http import HttpResponse, JsonResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import path
from django.utils.timezone import localdate, now
from django.views.decorators.http import require_POST
from django.views.static import serve
from django.views.decorators.csrf import ensure_csrf_cookie
from . import accounts, models as m, services, workspace

terms = "Draft v1 · Use your own verified address. Service membership does not confer voting rights. Reports require bank verification."
privacy = "Draft v1 · BRINGUP uses identity, address and phone for membership, giving and receipts. Optional updates and recognition are separate. Contact contact@bringupus.org for corrections."


def policy_version():
    return hashlib.sha256(f"{terms}\0{privacy}".encode()).hexdigest()


class Agreement(forms.Form):
    policy = forms.CharField(widget=forms.HiddenInput, initial=policy_version)
    accept = forms.BooleanField(label="I accept the terms · 이용약관 동의")
    consent = forms.BooleanField(
        label="I agree to required data use · 개인정보 필수 처리 동의"
    )

    def clean_policy(self):
        if self.cleaned_data["policy"] != policy_version():
            raise ValidationError("약관이 변경되었습니다. 새로고침 후 다시 확인하세요.")
        return self.cleaned_data["policy"]


class Signup(Agreement, UserCreationForm):
    first_name = forms.CharField(label="이름 · First name", max_length=70)
    last_name = forms.CharField(label="성 · Last name", max_length=70)
    email = forms.EmailField(label="이메일 · Email", max_length=150)
    field_order = [
        "first_name",
        "last_name",
        "email",
        "password1",
        "password2",
        "accept",
        "consent",
        "policy",
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].label = "비밀번호 · Password"
        self.fields["password2"].label = "비밀번호 확인 · Confirm password"

    class Meta:
        model = m.User
        fields = ["first_name", "last_name", "email"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if m.User.objects.filter(username__iexact=email).exists():
            raise ValidationError("Account exists. Sign in or contact support.")
        return email


ProfileForm = forms.modelform_factory(
    m.Profile,
    exclude=["user"],
    labels={
        "kind": "회원 유형 · Type",
        "organization": "단체명 · Organization",
        "phone": "전화번호 · Phone",
        "street": "도로명 주소 · Street",
        "city": "도시 · City",
        "region": "주·도 · Region",
        "postal": "우편번호 · ZIP",
        "country": "국가 코드 · Country",
        "language": "선호 언어 · Language",
        "news": "소식 수신 (선택) · Newsletter",
        "recognition": "이름 공개 (선택) · Recognition",
    },
    help_texts={
        "phone": "국가번호 포함 · +12025550101",
        "country": "두 글자 코드 · US, KR, CA",
    },
)
Report = forms.modelform_factory(
    m.Claim,
    exclude=["donor"],
    widgets={"date": forms.DateInput(attrs={"type": "date"})},
)


def limited(req, scope):
    key = scope + req.META.get("REMOTE_ADDR", "unknown")
    cache.add(key, 0, 300)
    return cache.incr(key) > 10


def signup(req):
    form = Signup(req.POST or None)
    profile = ProfileForm(req.POST or None)
    if req.method == "POST":
        if limited(req, "join"):
            return HttpResponse(status=429)
        if form.is_valid() and profile.is_valid():
            try:
                with transaction.atomic():
                    user = form.save(commit=False)
                    user.username = user.email = form.cleaned_data["email"]
                    user.is_active = False
                    user.save()
                    p = profile.save(commit=False)
                    p.user = user
                    p.save()
                    record(p, "signup")
                    link = req.build_absolute_uri(
                        f"/verify/{user.pk}/{tokens.make_token(user)}"
                    )
                    EmailMessage(
                        "Verify your BRINGUP account", link, to=[user.email]
                    ).send()
            except (IntegrityError, OSError):
                form.add_error(None, "Registration failed. Please retry.")
            else:
                return render(
                    req,
                    "page.html",
                    {"title": "Check your email · 인증 메일을 확인하세요"},
                )
    return render(
        req,
        "page.html",
        dict(
            title="회원가입 · Join BRINGUP",
            submit="인증 메일 요청 · Join",
            form=form,
            extra=profile,
            terms=terms,
            privacy=privacy,
        ),
    )


def record(p, event):
    m.Consent.objects.create(
        profile=p,
        snapshot=dict(
            event=event,
            policy=policy_version(),
            terms=terms,
            privacy=privacy,
            language=p.language,
            news=p.news,
            recognition=p.recognition,
            required=event != "withdrawal",
        ),
    )


def welcome_member(user, member, portal_url):
    if settings.EMAIL_BACKEND not in {
        "portal.workspace.GmailBackend",
        "django.core.mail.backends.filebased.EmailBackend",
        "django.core.mail.backends.locmem.EmailBackend",
    }:
        return
    if user.profile.language == "ko":
        subject = "BRINGUP 회원가입이 완료되었습니다"
        body = f"회원번호는 {member}입니다.\n\n회원 로그인\n{portal_url}\n\n회원번호는 송금 메모에 사용할 수 있습니다. 비밀번호는 공유하지 마세요."
    else:
        subject = "Welcome to BRINGUP"
        body = f"Your member ID is {member}.\n\nSign in\n{portal_url}\n\nYou can include your member ID in a donation memo. Keep your password private."
    try:
        sent = EmailMessage(subject, body, to=[user.email]).send()
    except OSError:
        sent = False
    services.audit(user, "welcome_created" if sent else "welcome_failed", member)


@never_cache
def verify(req, pk, token):
    with transaction.atomic():
        u = get_object_or_404(
            m.User.objects.select_for_update(of=("self",)),
            pk=pk,
            is_active=False,
            profile__isnull=False,
            profile__member=None,
        )
        if not tokens.check_token(u, token):
            raise Http404
        if req.method == "POST":
            member = m.Member.objects.create(profile=u.profile)
            m.Donor.objects.create(
                member=member,
                name=u.profile.organization or u.get_full_name(),
                email=u.email,
            )
            u.is_active = True
            u.save()
            services.audit(u, "verified", member)
            portal_url = req.build_absolute_uri(
                f"/member-login?lang={u.profile.language}"
            )
            transaction.on_commit(
                lambda: welcome_member(u, member, portal_url), robust=True
            )
            return redirect("/member-login")
    return render(
        req, "page.html", dict(title="Verify email · 이메일 인증", form=forms.Form())
    )


@never_cache
@login_required
def dashboard(req):
    member = get_object_or_404(m.Member, profile__user=req.user)
    donor = member.donor
    form = Report(req.POST or None, initial={"date": localdate(), "method": "Zelle"})
    if req.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.donor = donor
        obj.save()
        services.audit(req.user, "report", obj)
        return redirect("/dashboard")
    gifts = m.Entry.objects.filter(confirmed=True, claim__donor=donor)
    totals = {}
    for year, amount in gifts.values_list("date__year", "amount").iterator():
        totals[year] = totals.get(year, Decimal("0.00")) + amount
    selected = req.GET.get("year", "")
    if selected:
        if selected not in {str(year) for year in totals}:
            raise Http404
        selected = int(selected)
        gifts = gifts.filter(date__year=selected)
    active = m.Allocation.objects.filter(
        entry_id=OuterRef("pk"), active=True, receipt__void=False, receipt__donor=donor
    )
    gifts = (
        gifts.select_related("claim")
        .annotate(pdf_id=Subquery(active.values("receipt_id")[:1]))
        .order_by("-date", "-pk")
    )
    return render(
        req,
        "page.html",
        dict(
            title="My BRINGUP",
            member=member,
            total=totals.get(localdate().year, 0),
            years=sorted(totals, reverse=True),
            selected=selected,
            subtotal=totals[selected] if selected else sum(totals.values()),
            gifts=Paginator(gifts, 20).get_page(req.GET.get("page")),
            claims=donor.claim_set.exclude(entry__confirmed=True)
            .select_related("entry")
            .order_by("-pk"),
            receipts=donor.receipt_set.filter(void=False)
            .defer("document")
            .order_by("-pk"),
            events=m.Event.objects.filter(starts__gte=now()),
            registrations=member.volunteer_set.all(),
            form=form,
        ),
    )


@never_cache
@login_required
@transaction.atomic
def profile(req):
    p = get_object_or_404(m.Profile, user=req.user)
    history = p.consent_set.order_by("-pk")
    latest = history.first()
    changed = not latest or latest.snapshot.get("policy") != policy_version()
    agreement = Agreement(req.POST or None) if changed else None
    form = ProfileForm(req.POST or None, instance=p)
    if (
        req.method == "POST"
        and form.is_valid()
        and (not changed or agreement.is_valid())
    ):
        form.save()
        sync_donor(p)
        if "language" in form.changed_data:
            req.saved_language = p.language
        if changed:
            record(p, "renewal")
        elif {"news", "recognition", "language"}.intersection(form.changed_data):
            record(p, "preferences")
        services.audit(req.user, "profile", p)
        return redirect("/dashboard")
    return render(
        req,
        "page.html",
        dict(
            title="내 정보 수정",
            account=True,
            form=form,
            extra=agreement,
            history=history,
            terms=terms if changed else None,
            privacy=privacy if changed else None,
        ),
    )


@login_required
@require_POST
def attend(req, pk):
    member = get_object_or_404(m.Member, profile__user=req.user)
    event = get_object_or_404(m.Event, pk=pk, starts__gte=now())
    m.Volunteer.objects.get_or_create(event=event, member=member)
    return redirect("/dashboard")


@login_required
def receipt(req, pk):
    qs = m.Receipt.objects.filter(void=False)
    if not req.user.has_perm("portal.view_receipt"):
        qs = qs.filter(donor__member__profile__user=req.user)
    r = get_object_or_404(qs, pk=pk)
    services.audit(req.user, "download", r)
    return HttpResponse(
        bytes(r.document),
        content_type="application/pdf",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'attachment; filename="BRINGUP-{pk}.pdf"',
        },
    )


class Upload(forms.Form):
    file = forms.FileField()


@permission_required("portal.add_entry", raise_exception=True)
def upload(req):
    form = Upload(req.POST or None, req.FILES or None)
    if req.method == "POST" and "preview" in req.POST:
        key = f"csv:{req.user.pk}:{req.POST['preview']}"
        pending = cache.get(key)
        if not pending:
            return HttpResponse("Preview expired. Upload again.", status=409)
        data, expected = pending
        cache.delete(key)
        try:
            count = services.ingest(req.user, io.StringIO(data), expected=expected)
        except (ValidationError, IntegrityError):
            return HttpResponse("Transactions changed. Preview again.", status=409)
        messages.success(req, f"{count} imported")
        return redirect("/admin/portal/entry/")
    if req.method == "POST" and form.is_valid():
        f = form.cleaned_data["file"]
        if f.size > 2000000:
            return HttpResponse(status=413)
        try:
            data = f.read().decode("utf-8-sig")
            plan = services.plan_import(req.user, io.StringIO(data))
        except (ValidationError, UnicodeError, services.csv.Error, IntegrityError):
            form.add_error(
                None, "Invalid CSV or conflicting transaction. No rows imported."
            )
        else:
            token = secrets.token_hex(24)
            if plan["new"]:
                cache.set(f"csv:{req.user.pk}:{token}", (data, plan), 600)
            return render(
                req, "page.html", dict(title="Review CSV", plan=plan, preview=token)
            )
    return render(req, "page.html", dict(title="Import USD gifts · CSV", form=form))


class SummaryPeriod(forms.Form):
    start = forms.DateField(
        required=False,
        label="시작일",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    end = forms.DateField(
        required=False,
        label="종료일",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["start"] > data["end"]:
            raise ValidationError("종료일은 시작일과 같거나 그 이후여야 합니다.")
        return data


@never_cache
@permission_required("portal.export_summary", raise_exception=True)
def summary(req, preview=False, sheets=False):
    if sheets and not workspace.context(req)["workspace_reports"]:
        raise Http404
    period = SummaryPeriod(req.GET)
    context = dict(period=period, title="Financial summary · 기부금 집계")
    if not period.is_valid():
        return render(req, "page.html", context, status=400)
    entries = m.Entry.objects.filter(confirmed=True)
    params = {k: v.isoformat() for k, v in period.cleaned_data.items() if v}
    if "start" in params:
        entries = entries.filter(date__gte=params["start"])
    if "end" in params:
        entries = entries.filter(date__lte=params["end"])
    # Accumulate Decimal values directly to avoid SQLite floating-point SUM.
    groups = {}
    total = Decimal("0.00")
    count = 0
    for year, fund, method, amount in entries.values_list(
        "date__year", "claim__fund", "method", "amount"
    ).iterator():
        key = (year, fund or "Unassigned", method)
        groups[key] = groups.get(key, 0) + amount
        total += amount
        count += 1
    rows = [(*key, f"{value:.2f}") for key, value in sorted(groups.items())]
    if sheets:
        if not rows:
            return HttpResponse("저장할 집계가 없습니다.", status=400)
        try:
            sheet_id = workspace.spreadsheet(rows, params)
        except OSError:
            services.audit(req.user, "sheets_failed", req.user)
            return HttpResponse(
                "저장 결과를 확인할 수 없습니다. 재시도 전 Drive를 확인하세요.",
                status=503,
            )
        services.audit(req.user, "sheets_export", req.user, reason=sheet_id)
        messages.success(req, "재무 계정의 Google Drive에 집계표를 저장했습니다.")
        return redirect("/reports?" + urlencode(params))
    if preview:
        context.update(
            rows=rows, grand=f"{total:.2f}", count=count, query=urlencode(params)
        )
        return render(req, "page.html", context)
    out = io.StringIO()
    writer = services.csv.writer(out)
    writer.writerow(["year", "fund", "method", "USD"])
    writer.writerows(rows)
    return HttpResponse(
        out.getvalue(),
        content_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="summary.csv"'},
    )


class Contact(forms.Form):
    email = forms.EmailField()
    topic = forms.ChoiceField(
        choices=[(v, v) for v in ["volunteer", "partner", "account", "events"]]
    )
    message = forms.CharField(max_length=450)


@require_POST
def contact(req):
    if limited(req, "contact"):
        return JsonResponse({}, status=429)
    form = Contact(req.POST)
    if not form.is_valid():
        return JsonResponse({}, status=400)
    d = form.cleaned_data
    try:
        sent = EmailMessage(
            "[BRINGUP] " + d["topic"],
            d["message"],
            to=["contact@bringupus.org"],
            reply_to=[d["email"]],
        ).send()
    except OSError:
        sent = False
    return JsonResponse(
        {
            "preview": "filebased" in settings.EMAIL_BACKEND
            or "locmem" in settings.EMAIL_BACKEND
        },
        status=200 if sent else 503,
    )


@never_cache
@ensure_csrf_cookie
def home(req):
    html = (settings.BASE.parent / "index.html").read_text(encoding="utf-8")
    if req.user.is_authenticated:
        links = (
            '<a data-portal="/admin/" data-i18n="navStaff"></a>'
            if req.user.is_staff
            else '<a data-portal="/dashboard" data-i18n="navDashboard"></a>'
            '<a data-portal="/profile" data-i18n="navProfile"></a>'
        )
        html = html.replace(
            "<!-- signed-in-actions -->",
            f'<template id="session-actions">{links}'
            '<form method="post" action="/logout">'
            f'<input type="hidden" name="csrfmiddlewaretoken" value="{get_token(req)}">'
            '<button type="submit" data-i18n="navLogout"></button></form></template>',
        )
    return HttpResponse(
        html.replace(
            'name="bringup-portal" content=""',
            'name="bringup-portal" content="' + req.build_absolute_uri("/") + '"',
        )
    )


def asset(req, name):
    if name not in [
        "community.js",
        "community.css",
        "logo.png",
        "symbol.png",
        "baseco-singing.jpg",
        "baseco-singing.gif",
        "baseco-guitar.jpg",
        "baseco-choir.jpg",
        "baseco-community.jpg",
        "hyeyoung-lee.jpg",
    ]:
        raise Http404
    return serve(req, name, document_root=settings.BASE.parent)


def sync_donor(profile):
    user = profile.user
    name = (
        profile.organization if profile.kind == "Organization" else user.get_full_name()
    )
    m.Donor.objects.filter(member__profile=profile).update(name=name, email=user.email)


urlpatterns = [
    path("workspace/start", workspace.start),
    path("workspace/callback", workspace.callback),
    path("reports/sheets", require_POST(summary), {"sheets": True}),
    path("", home),
    path("admin/", admin.site.urls),
    path("signup", signup),
    path("verify/<int:pk>/<str:token>", verify),
    path(
        "member-login",
        auth.LoginView.as_view(
            template_name="page.html",
            authentication_form=accounts.Login,
            extra_context={"title": "회원 로그인", "submit": "로그인 · Sign in"},
        ),
    ),
    path("logout", auth.LogoutView.as_view()),
    path("dashboard", dashboard),
    path("profile", profile),
    path("account/<str:action>", accounts.manage),
    path("attend/<int:pk>", attend),
    path("receipt/<int:pk>", receipt),
    path("import", upload),
    path("summary", summary),
    path("reports", summary, {"preview": True}),
    path("contact", contact),
    path("<str:name>", asset),
]
