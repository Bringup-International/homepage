from django.utils import translation
from django.utils.cache import patch_vary_headers


def member_language(get_response):
    def middleware(request):
        if not request.path.startswith(
            (
                "/member-login",
                "/signup",
                "/dashboard",
                "/profile",
                "/account/",
                "/verify/",
            )
        ):
            return get_response(request)
        chosen = request.GET.get("lang") if request.method == "GET" else None
        language = (
            chosen if chosen in ("ko", "en") else request.COOKIES.get("bringup_ui")
        )
        if language not in ("ko", "en"):
            language = getattr(getattr(request.user, "profile", None), "language", "ko")
        request.member_language = language
        with translation.override(language):
            response = get_response(request)
        patch_vary_headers(response, ("Cookie",))
        response.headers["Content-Language"] = language
        if chosen in ("ko", "en") or hasattr(request, "saved_language"):
            response.set_cookie(
                "bringup_ui",
                getattr(request, "saved_language", language),
                max_age=31536000,
                samesite="Lax",
                secure=request.is_secure(),
            )
        return response

    return middleware
