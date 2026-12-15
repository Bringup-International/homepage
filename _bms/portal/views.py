import io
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
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import path
from django.utils.timezone import localdate, now
from django.views.decorators.http import require_POST
from django.views.static import serve
from django.views.decorators.csrf import ensure_csrf_cookie
from . import models as m, services

terms = "Draft v1 · Use your own verified address. Service membership does not confer voting rights. Reports require bank verification."
privacy = "Draft v1 · BRINGUP uses identity, address and phone for membership, giving and receipts. Optional updates and recognition are separate. Contact contact@bringupus.org for corrections."


class Signup(UserCreationForm):
    first_name = forms.CharField(max_length=70)
    last_name = forms.CharField(max_length=70)
    email = forms.EmailField(max_length=150)
    accept = forms.BooleanField(label="I accept the terms · 이용약관 동의")
    consent = forms.BooleanField(
        label="I agree to required data use · 개인정보 필수 처리 동의"
    )

    class Meta:
        model = m.User
        fields = ["first_name", "last_name", "email"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if m.User.objects.filter(username__iexact=email).exists():
            raise ValidationError("Account exists. Sign in or contact support.")
        return email


ProfileForm = forms.modelform_factory(m.Profile, exclude=["user"])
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
                    record(p)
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
            title="Join BRINGUP · 회원가입",
            form=form,
            extra=profile,
            terms=terms,
            privacy=privacy,
        ),
    )


def record(p):
    m.Consent.objects.create(
        profile=p,
        snapshot=dict(
            terms=terms,
            privacy=privacy,
            language=p.language,
            news=p.news,
            recognition=p.recognition,
            required=True,
        ),
    )


def verify(req, pk, token):
    with transaction.atomic():
        u = get_object_or_404(
            m.User.objects.select_for_update(),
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
            return redirect("/member-login")
    return render(
        req, "page.html", dict(title="Verify email · 이메일 인증", form=forms.Form())
    )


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
    total = m.Entry.objects.filter(
        confirmed=True, claim__donor=donor, date__year=localdate().year
    ).aggregate(Sum("amount"))["amount__sum"]
    return render(
        req,
        "page.html",
        dict(
            title="My BRINGUP",
            member=member,
            total=total or 0,
            claims=donor.claim_set.order_by("-pk"),
            receipts=donor.receipt_set.filter(void=False),
            events=m.Event.objects.filter(starts__gte=now()),
            registrations=member.volunteer_set.all(),
            form=form,
        ),
    )


@login_required
@transaction.atomic
def profile(req):
    p = get_object_or_404(m.Profile, user=req.user)
    form = ProfileForm(req.POST or None, instance=p)
    if req.method == "POST" and form.is_valid():
        form.save()
        record(p)
        services.audit(req.user, "profile", p)
        return redirect("/dashboard")
    return render(req, "page.html", dict(title="My profile · 내 정보", form=form))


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
    if req.method == "POST" and form.is_valid():
        f = form.cleaned_data["file"]
        if f.size > 2000000:
            return HttpResponse(status=413)
        try:
            count = services.ingest(req.user, io.StringIO(f.read().decode("utf-8-sig")))
        except (ValidationError, UnicodeError, services.csv.Error, IntegrityError):
            form.add_error(
                None, "Invalid CSV or conflicting transaction. No rows imported."
            )
        else:
            messages.success(req, f"{count} imported")
            return redirect("/admin/portal/entry/")
    return render(req, "page.html", dict(title="Import USD gifts · CSV", form=form))


@permission_required("portal.view_entry", raise_exception=True)
def summary(req):
    rows = (
        m.Entry.objects.filter(confirmed=True)
        .values("date__year", "claim__fund", "method")
        .annotate(total=Sum("amount"))
        .order_by("date__year", "claim__fund", "method")
    )
    out = io.StringIO()
    writer = services.csv.writer(out)
    writer.writerow(["year", "fund", "method", "USD"])
    for row in rows:
        writer.writerow(
            [row[k] for k in ["date__year", "claim__fund", "method", "total"]]
        )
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


@ensure_csrf_cookie
def home(req):
    html = (settings.BASE.parent / "index.html").read_text()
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


urlpatterns = [
    path("", home),
    path("admin/", admin.site.urls),
    path("signup", signup),
    path("verify/<int:pk>/<str:token>", verify),
    path(
        "member-login",
        auth.LoginView.as_view(
            template_name="page.html",
            extra_context={"title": "Sign in · 이메일로 로그인"},
        ),
    ),
    path("logout", auth.LogoutView.as_view()),
    path("dashboard", dashboard),
    path("profile", profile),
    path("attend/<int:pk>", attend),
    path("receipt/<int:pk>", receipt),
    path("import", upload),
    path("summary", summary),
    path("contact", contact),
    path("<str:name>", asset),
]
