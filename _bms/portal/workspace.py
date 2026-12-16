"""Workspace employee identity, transactional mail and aggregate reports."""

import base64
import hashlib
import secrets
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.backends import ModelBackend
from django.core.mail.backends.base import BaseEmailBackend
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from django.utils.crypto import constant_time_compare
from django.utils.timezone import now
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2.id_token import verify_oauth2_token

from . import models as m, services

SCOPES = {
    "gmail": "https://www.googleapis.com/auth/gmail.send",
    "sheets": "https://www.googleapis.com/auth/drive.file",
}
STAFF_BACKEND = "portal.workspace.StaffBackend"


def context(request):
    return {
        "workspace_login": STAFF_BACKEND in settings.AUTHENTICATION_BACKENDS,
        "workspace_reports": bool(getattr(settings, "SHEETS_CREDENTIALS", None)),
    }


class MemberBackend(ModelBackend):
    def authenticate(self, request, **kwargs):
        user = super().authenticate(request, **kwargs)
        if user and not (user.is_staff or user.is_superuser):
            return user

    def get_user(self, user_id):
        user = super().get_user(user_id)
        if user and not (user.is_staff or user.is_superuser):
            return user


class StaffBackend(ModelBackend):
    def authenticate(self, request, **kwargs):
        return None

    def get_user(self, user_id):
        user = super().get_user(user_id)
        if user and user.is_staff and user.email in settings.WORKSPACE_STAFF.values():
            return user


def b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii")


@never_cache
@require_POST
def start(request):
    if not context(request)["workspace_login"]:
        raise Http404
    state, nonce, verifier = (secrets.token_urlsafe(40) for _ in range(3))
    callback = request.build_absolute_uri("/workspace/callback")
    request.session["workspace_flow"] = [
        state,
        nonce,
        verifier,
        callback,
        now().timestamp(),
    ]
    params = dict(
        client_id=settings.GOOGLE_CLIENT_ID,
        response_type="code",
        scope="openid email",
        hd=settings.WORKSPACE_DOMAIN,
        state=state,
        nonce=nonce,
        redirect_uri=callback,
        prompt="select_account",
        code_challenge=b64(hashlib.sha256(verifier.encode()).digest()).rstrip("="),
        code_challenge_method="S256",
    )
    return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params))


@never_cache
@require_GET
def callback(request):
    flow = request.session.pop("workspace_flow", None)
    denied = HttpResponse("직원 로그인 실패 · Staff sign-in denied", status=403)
    if not context(request)["workspace_login"] or not flow:
        return denied
    state, nonce, verifier, uri, issued = flow
    if (
        not constant_time_compare(state, request.GET.get("state", ""))
        or not request.GET.get("code")
        or now().timestamp() - issued > 300
    ):
        return denied
    try:
        response = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "code": request.GET["code"],
                "redirect_uri": uri,
                "code_verifier": verifier,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        response.raise_for_status()
        claims = verify_oauth2_token(
            response.json()["id_token"], Request(), settings.GOOGLE_CLIENT_ID
        )
        email = settings.WORKSPACE_STAFF.get(claims["sub"])
        if (
            not email
            or claims.get("nonce") != nonce
            or claims.get("hd") != settings.WORKSPACE_DOMAIN
            or claims.get("email_verified") is not True
            or claims.get("email") != email
        ):
            return denied
        user = m.User.objects.get(email=email, is_active=True, is_staff=True)
    except (
        KeyError,
        ValueError,
        GoogleAuthError,
        requests.RequestException,
        m.User.DoesNotExist,
        m.User.MultipleObjectsReturned,
    ):
        return denied
    login(request, user, backend=STAFF_BACKEND)
    services.audit(user, "workspace_login", user)
    return redirect("/admin/")


def publish(kind, url, payload):
    path = getattr(settings, kind.upper() + "_CREDENTIALS")
    try:
        creds = Credentials.from_authorized_user_file(path, scopes=[SCOPES[kind]])
        creds.refresh(Request())
        response = requests.post(
            url,
            json=payload,
            headers={"Authorization": "Bearer " + creds.token},
            timeout=15,
        )
        response.raise_for_status()
        return response.json()
    except (GoogleAuthError, ValueError, OSError, requests.RequestException) as exc:
        raise OSError("Workspace request failed") from exc


class GmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for mail in email_messages:
            try:
                if mail.bcc or mail.from_email != settings.DEFAULT_FROM_EMAIL:
                    raise OSError("Unsupported sender or Bcc")
                raw = b64(mail.message().as_bytes(linesep="\r\n"))
                result = publish(
                    "gmail",
                    "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                    {"raw": raw},
                )
                if not result.get("id"):
                    raise OSError("Gmail delivery not acknowledged")
                sent += 1
            except OSError:
                if not self.fail_silently:
                    raise
        return sent


def spreadsheet(rows, params):
    title = (
        "BRINGUP USD · " + params.get("start", "All") + " – " + params.get("end", "All")
    )
    data = [
        {"values": [{"userEnteredValue": {"stringValue": str(cell)}} for cell in row]}
        for row in [("Year", "Fund", "Method", "USD"), *rows]
    ]
    for item, row in zip(data[1:], rows):
        item["values"][3]["userEnteredValue"] = {"numberValue": float(row[3])}
    result = publish(
        "sheets",
        "https://sheets.googleapis.com/v4/spreadsheets",
        {
            "properties": {"title": title},
            "sheets": [
                {"properties": {"title": "Summary"}, "data": [{"rowData": data}]}
            ],
        },
    )
    if not result.get("spreadsheetId"):
        raise OSError("Report not acknowledged")
    return result["spreadsheetId"]
