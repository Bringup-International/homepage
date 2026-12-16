import secrets
import time
from smtplib import SMTPException

from django import forms
from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.core.mail import EmailMessage
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters

from . import models as m, services


class Login(AuthenticationForm):
    username = forms.EmailField(
        label="이메일 · Email",
        widget=forms.EmailInput(attrs={"autocomplete": "username"}),
    )
    password = forms.CharField(
        label="비밀번호 · Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def clean_username(self):
        return self.cleaned_data["username"].lower()


class Name(forms.Form):
    first_name = forms.CharField(label="이름 · First name", max_length=70)
    last_name = forms.CharField(label="성 · Last name", max_length=70)


class Confirm(forms.Form):
    password = forms.CharField(
        label="현재 비밀번호",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class Email(Confirm):
    email = forms.EmailField(label="새 이메일 주소", max_length=150)
    field_order = ["email", "password"]

    def clean_email(self):
        address = self.cleaned_data["email"].lower()
        if m.User.objects.filter(username__iexact=address).exists():
            raise forms.ValidationError("사용할 수 없는 이메일 주소입니다.")
        return address


class Code(forms.Form):
    code = forms.RegexField(
        r"^[0-9]{8}$",
        label="인증번호 8자리",
        widget=forms.TextInput(
            attrs={"inputmode": "numeric", "autocomplete": "one-time-code"}
        ),
    )


class Withdraw(Confirm):
    agree = forms.BooleanField(
        label="로그인과 영수증 열람이 중단되는 것을 확인했습니다."
    )


PAGES = {
    "name": (
        Name,
        "성명 변경",
        "변경사항 저장",
        "변경한 이름은 앞으로 발급할 문서에 적용됩니다. 단체 회원은 단체명을 사용합니다.",
    ),
    "email": (
        Email,
        "이메일 변경",
        "인증번호 보내기",
        "새 이메일 인증이 끝날 때까지 기존 주소로 로그인할 수 있습니다.",
    ),
    "verify": (
        Code,
        "새 이메일 인증",
        "인증하고 변경",
        "같은 브라우저에서 10분 안에 입력하세요. 로컬 테스트에서는 mail 폴더에 인증번호가 저장됩니다.",
    ),
    "password": (
        PasswordChangeForm,
        "비밀번호 변경",
        "비밀번호 변경",
        "저장하면 다른 기기에서는 다시 로그인해야 합니다.",
    ),
    "withdraw": (
        Withdraw,
        "회원 탈퇴",
        "탈퇴하고 로그아웃",
        "계정을 비활성화하고 소식 수신과 이름 공개를 중단합니다. 회원번호, 개인정보, 동의 및 기부 기록은 보존됩니다. 같은 이메일로 다시 가입할 수 없습니다.",
    ),
}


@never_cache
@login_required
@sensitive_post_parameters()
@transaction.atomic
def manage(req, action):
    from .views import limited, record, sync_donor

    if action not in PAGES:
        raise Http404
    user = get_object_or_404(
        m.User.objects.select_for_update(), pk=req.user.pk, is_active=True
    )
    profile = get_object_or_404(m.Profile, user=user, member__isnull=False)
    if action == "withdraw" and (user.is_staff or user.is_superuser):
        return HttpResponse("관리자 계정은 담당자에게 문의하세요.", status=403)
    cls, title, submit, note = PAGES[action]
    post = req.POST if req.method == "POST" else None
    if post is not None and limited(req, f"account:{user.pk}:{action}:"):
        return HttpResponse("잠시 후 다시 시도하세요.", status=429)
    pending = req.session.get("email_change", {})
    if action == "verify" and (
        pending.get("user") != user.pk
        or pending.get("old") != user.email
        or pending.get("expires", 0) <= time.time()
        or pending.get("tries", 0) >= 5
    ):
        req.session.pop("email_change", None)
        messages.error(req, "인증번호를 새로 요청하세요.")
        return redirect("/account/email")
    if action == "password":
        form = cls(user, post)
        for key, label in zip(
            ("old_password", "new_password1", "new_password2"),
            ("현재 비밀번호", "새 비밀번호", "새 비밀번호 확인"),
        ):
            form.fields[key].label = label
    else:
        form = cls(
            post, initial={"first_name": user.first_name, "last_name": user.last_name}
        )
    if post is not None and form.is_valid():
        data = form.cleaned_data
        if "password" in data and not user.check_password(data["password"]):
            form.add_error("password", "현재 비밀번호를 확인하세요.")
        elif action == "email":
            code = f"{secrets.randbelow(10**8):08d}"
            try:
                sent = EmailMessage(
                    "BRINGUP · 이메일 변경 인증", code, to=[data["email"]]
                ).send()
            except (OSError, SMTPException):
                sent = False
            if sent:
                req.session["email_change"] = dict(
                    user=user.pk,
                    old=user.email,
                    new=data["email"],
                    digest=salted_hmac("email-change", code).hexdigest(),
                    expires=time.time() + 600,
                    tries=0,
                )
                return redirect("/account/verify")
            form.add_error(None, "인증번호를 보내지 못했습니다.")
        elif action == "verify":
            if not secrets.compare_digest(
                pending["digest"], salted_hmac("email-change", data["code"]).hexdigest()
            ):
                req.session["email_change"] = {**pending, "tries": pending["tries"] + 1}
                form.add_error("code", "인증번호를 확인하세요.")
            else:
                req.session.pop("email_change", None)
                user.username = user.email = pending["new"]
                try:
                    with transaction.atomic():
                        user.save(update_fields=["email", "username"])
                except IntegrityError:
                    messages.error(req, "사용할 수 없는 이메일 주소입니다.")
                    return redirect("/account/email")
                sync_donor(profile)
                services.audit(user, "email_changed", profile)
                messages.success(req, "로그인 이메일을 변경했습니다.")
                return redirect("/profile")
        elif action == "withdraw":
            profile.news = profile.recognition = False
            profile.save(update_fields=["news", "recognition"])
            record(profile, "withdrawal")
            user.is_active = False
            user.set_unusable_password()
            user.save(update_fields=["password", "is_active"])
            services.audit(user, "withdrawn", profile)
            logout(req)
            messages.success(req, "탈퇴가 완료되었습니다.")
            return redirect("/member-login")
        else:
            if action == "name":
                user.first_name, user.last_name = data["first_name"], data["last_name"]
                user.save(update_fields=["first_name", "last_name"])
                sync_donor(profile)
            else:
                form.save()
                update_session_auth_hash(req, user)
                req.session.pop("email_change", None)
            services.audit(user, action + "_changed", profile)
            messages.success(req, "변경사항을 저장했습니다.")
            return redirect("/profile")
    return render(
        req,
        "page.html",
        dict(title=title, form=form, submit=submit, note=note, action=action),
    )
