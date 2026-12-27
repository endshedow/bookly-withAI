from django.conf import settings
from django.middleware.csrf import CsrfViewMiddleware
from rest_framework import exceptions
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.utils import get_md5_hash_password


def require_csrf(request):
    raw = request._request
    check = CsrfViewMiddleware(lambda req: None)
    check.process_request(raw)
    if check.process_view(raw, lambda req: None, (), {}):
        raise exceptions.PermissionDenied("CSRF validation failed")


def attach_tokens(response, user):
    refresh = RefreshToken.for_user(user)
    response.data["access"] = str(refresh.access_token)
    response.set_cookie(
        "litora_refresh",
        str(refresh),
        max_age=7 * 86400,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite="Strict",
        path="/api/v1/auth/",
    )
    return response


def renew(request):
    from .models import User
    from rest_framework.response import Response

    try:
        token = RefreshToken(request.COOKIES.get("litora_refresh") or "")
        user = User.objects.get(pk=token["user_id"], is_active=True)
        # Token blacklist supports revocation on logout and password reset.
        if token.get("hash_password") != get_md5_hash_password(user.password):
            raise TokenError()
        return Response({"access": str(token.access_token)})
    except (TokenError, User.DoesNotExist, KeyError):
        raise exceptions.AuthenticationFailed("Session expired")


def revoke(request, response):
    try:
        RefreshToken(request.COOKIES.get("litora_refresh") or "").blacklist()
    except TokenError:
        pass
    response.delete_cookie("litora_refresh", path="/api/v1/auth/")
    return response


from django.contrib.auth.tokens import PasswordResetTokenGenerator


class EmailConfirmationToken(PasswordResetTokenGenerator):
    key_salt = "shelf.email-confirmation"

    def _make_hash_value(self, user, timestamp):
        return super()._make_hash_value(user, timestamp) + str(user.verified)


email_token = EmailConfirmationToken()
