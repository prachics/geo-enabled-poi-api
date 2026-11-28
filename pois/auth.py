"""Tenant authentication: an API key identifies exactly one tenant, and everything the request touches is scoped to it."""
from django.utils.translation import gettext_lazy as _
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import authentication, exceptions

from .models import Tenant


class TenantPrincipal:
    """Stand-in for a user: DRF needs an authenticated principal, and ours is the tenant itself."""

    is_authenticated = True

    def __init__(self, tenant: Tenant):
        self.tenant = tenant

    def __str__(self):
        return f"tenant:{self.tenant.slug}"


class TenantKeyAuthentication(authentication.BaseAuthentication):
    """`Authorization: Bearer <key>` or `X-API-Key: <key>`."""

    keyword = "Bearer"

    def authenticate(self, request):
        key = request.headers.get("X-API-Key")
        if not key:
            header = authentication.get_authorization_header(request).decode("latin-1")
            scheme, _sep, token = header.partition(" ")
            if scheme.lower() != self.keyword.lower() or not token.strip():
                return None
            key = token.strip()
        tenant = Tenant.objects.filter(api_key=key, is_active=True).first()
        if tenant is None:
            raise exceptions.AuthenticationFailed(_("Invalid or inactive API key."))
        return TenantPrincipal(tenant), tenant

    def authenticate_header(self, request):
        return self.keyword


class TenantKeyScheme(OpenApiAuthenticationExtension):
    target_class = "pois.auth.TenantKeyAuthentication"
    name = "TenantKey"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "description": "Tenant API key (or send it as X-API-Key)."}
