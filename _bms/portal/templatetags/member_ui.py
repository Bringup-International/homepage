from datetime import timedelta, timezone
from urllib.parse import urlencode

from django import template
from django.utils.translation import get_language

register = template.Library()


@register.simple_tag
def calendar_link(event):
    start = event.starts.astimezone(timezone.utc)
    end = start + timedelta(hours=1)
    return "https://calendar.google.com/calendar/render?" + urlencode(
        {
            "action": "TEMPLATE",
            "text": event.name,
            "dates": f"{start:%Y%m%dT%H%M%SZ}/{end:%Y%m%dT%H%M%SZ}",
        }
    )


@register.simple_tag
def ui(ko, en):
    return en if get_language() == "en" else ko


LABELS = {
    "내 정보 수정": "Edit profile",
    "회원 로그인": "Sign in",
    "성명 변경": "Change name",
    "이메일 변경": "Change email",
    "새 이메일 인증": "Verify new email",
    "비밀번호 변경": "Change password",
    "회원 탈퇴": "Close account",
    "변경사항 저장": "Save changes",
    "인증번호 보내기": "Send code",
    "인증하고 변경": "Verify and update",
    "탈퇴하고 로그아웃": "Close account and sign out",
    "현재 비밀번호": "Current password",
    "새 비밀번호": "New password",
    "새 비밀번호 확인": "Confirm new password",
    "새 이메일 주소": "New email address",
    "인증번호 8자리": "8-digit verification code",
    "로그인과 영수증 열람이 중단되는 것을 확인했습니다.": "I understand I will lose access to my account and receipts.",
    "변경한 이름은 앞으로 발급할 문서에 적용됩니다. 단체 회원은 단체명을 사용합니다.": "Future receipts will use your new name. Organization accounts use the organization name.",
    "새 이메일 인증이 끝날 때까지 기존 주소로 로그인할 수 있습니다.": "Use your current address to sign in until you verify your new email.",
    "같은 브라우저에서 10분 안에 입력하세요. 로컬 테스트에서는 mail 폴더에 인증번호가 저장됩니다.": "Enter the code in this browser within 10 minutes. Local test codes are saved in the mail folder.",
    "저장하면 다른 기기에서는 다시 로그인해야 합니다.": "You will need to sign in again on your other devices.",
    "계정을 비활성화하고 소식 수신과 이름 공개를 중단합니다. 회원번호, 개인정보, 동의 및 기부 기록은 보존됩니다. 같은 이메일로 다시 가입할 수 없습니다.": "Closing your account disables sign-in, newsletters and public recognition. We retain your member ID, personal information, consent and donation records. You cannot reuse this email to register.",
    "인증번호를 새로 요청하세요.": "Request a new verification code.",
    "로그인 이메일을 변경했습니다.": "Your sign-in email has changed.",
    "변경사항을 저장했습니다.": "Changes saved.",
    "탈퇴가 완료되었습니다.": "Your account has been closed.",
    "사용할 수 없는 이메일 주소입니다.": "This email address is unavailable.",
    "현재 비밀번호를 확인하세요.": "Check your current password.",
    "인증번호를 확인하세요.": "Check your verification code.",
    "인증번호를 보내지 못했습니다.": "Could not send your code.",
    "약관이 변경되었습니다. 새로고침 후 다시 확인하세요.": "Terms have changed. Reload and review them again.",
}

KOREAN = {
    "Date": "기부일",
    "Amount": "금액",
    "Method": "기부 방식",
    "Fund": "기금",
    "Individual": "개인",
    "Household": "가족",
    "Organization": "단체",
    "General": "일반",
    "Development": "개발",
    "Relief": "구호",
    "Exchange": "교류",
    "Check": "수표",
    "Cash": "현금",
    "Card": "카드",
    "signup": "가입",
    "renewal": "재동의",
    "preferences": "수신 설정 변경",
    "withdrawal": "탈퇴",
    "Account exists. Sign in or contact support.": "이미 등록된 계정입니다. 로그인하거나 담당자에게 문의하세요.",
    "Registration failed. Please retry.": "가입하지 못했습니다. 다시 시도하세요.",
    "Provide organization name": "단체명을 입력하세요.",
    "Region required": "주 또는 도를 입력하세요.",
    "Invalid ZIP": "미국 우편번호를 확인하세요.",
    "Postal code required": "우편번호를 입력하세요.",
    "Include country code, e.g. +12025550101": "국가번호를 포함하세요. 예시 +12025550101",
}


@register.filter
def local_text(value):
    text = str(value)
    english = get_language() == "en"
    if " · " in text and text not in LABELS:
        left, right = text.split(" · ", 1)
        if left.isascii() != right.isascii():
            return left if left.isascii() == english else right
    return (LABELS if english else KOREAN).get(text, text)


@register.simple_tag
def member_form(form):
    if not form:
        return ""
    for name, field in form.fields.items():
        bound = form[name]
        bound.label = field.label = local_text(bound.label)
        if name in ("kind", "method", "fund"):
            field.choices = [(key, local_text(label)) for key, label in field.choices]
        if name == "phone":
            field.help_text = (
                ui("국가번호 포함", "Include country code") + " · +12025550101"
            )
        if name == "country":
            field.help_text = ui("두 글자 코드", "Two-letter code") + " · US, KR, CA"
        bound.help_text = field.help_text
    for errors in form.errors.values():
        for error in errors.as_data():
            error.message = local_text(error.message)
    return form.as_div()
