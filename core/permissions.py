from django.conf import settings
from rest_framework.permissions import BasePermission


class TokenPermission(BasePermission):
    """
    Require Authorization: Bearer <API_TOKEN> header.
    If API_TOKEN is empty in Django settings, permission is open (dev mode).
    """

    def has_permission(self, request, view):
        token = getattr(settings, "API_TOKEN", "")
        if not token:
            return True
        auth = request.headers.get("Authorization", "")
        return auth == f"Bearer {token}"
