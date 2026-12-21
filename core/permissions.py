import hmac

from django.conf import settings
from rest_framework.permissions import BasePermission


class TokenPermission(BasePermission):
    """
    Require Authorization: Bearer <API_TOKEN> header.
    If API_TOKEN is empty, allow only in DEBUG mode (fail-closed in production).
    """

    def has_permission(self, request, view):
        token = getattr(settings, "API_TOKEN", "")
        if not token:
            return bool(settings.DEBUG)
        auth = request.headers.get("Authorization", "")
        return hmac.compare_digest(auth, f"Bearer {token}")
