from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken


def logout(user, refresh):
    """Blacklist the refresh token so it can never create new access tokens."""
    try:
        token = RefreshToken(refresh)
    except TokenError as exc:
        raise ValidationError({"refresh": ["This token is invalid or expired."]}) from exc

    if str(token[api_settings.USER_ID_CLAIM]) != str(user.pk):
        raise ValidationError({"refresh": ["This token belongs to another account."]})
    token.blacklist()
