"""Which login a provider identity signs in as. See openspec/specs/single-sign-on.

Not in AUTHENTICATION_BACKENDS: only the callback view uses it, so password
sign-in never touches the provider. A login it returns is signed in with
Django's ModelBackend, like any other.
"""

import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import SuspiciousOperation
from django.db import transaction
from django.utils import timezone
from mozilla_django_oidc.auth import OIDCAuthenticationBackend

from .models import ProviderIdentity
from .provider import callback_url, oidc_setting


class SignInRefused(Exception):
    """The provider vouched for someone, but they can't be given a login.
    `reason` is what the sign-in page is told: unverified or ambiguous."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _audience(claim):
    return claim if isinstance(claim, list) else [claim]


class ProviderBackend(OIDCAuthenticationBackend):
    get_settings = staticmethod(oidc_setting)

    def get_token(self, payload):
        payload["redirect_uri"] = callback_url(self.request)
        return super().get_token(payload)

    def verify_token(self, token, **kwargs):
        payload = super().verify_token(token, **kwargs)
        # The library checks the signature, expiry and nonce, not who issued
        # the token or who it's for.
        if str(payload.get("iss", "")).rstrip("/") != settings.OIDC_ISSUER:
            raise SuspiciousOperation("ID token from another issuer.")
        if settings.OIDC_CLIENT_ID not in _audience(payload.get("aud")):
            raise SuspiciousOperation("ID token for another client.")
        if not payload.get("sub"):
            raise SuspiciousOperation("ID token without a subject.")
        return payload

    def get_or_create_user(self, access_token, id_token, payload):
        claims = self.get_userinfo(access_token, id_token, payload)
        subject = str(payload["sub"])
        if str(claims.get("sub", subject)) != subject:
            raise SuspiciousOperation("Userinfo is about someone else.")
        with transaction.atomic():
            identity = ProviderIdentity.objects.select_related("user").filter(
                issuer=settings.OIDC_ISSUER, subject=subject
            ).first()
            if identity is None:
                identity = ProviderIdentity(user=self._login_for(claims), issuer=settings.OIDC_ISSUER, subject=subject)
            name = str(claims.get("name") or "").strip()[:150]
            if name:
                identity.display_name = name
            identity.last_sign_in_at = timezone.now()
            identity.save()
        return identity.user

    def _login_for(self, claims):
        """An unlinked identity: the one login with its verified email, or a
        new login."""
        email = str(claims.get("email") or "").strip()
        if not email or claims.get("email_verified") is not True:
            raise SignInRefused("unverified")
        User = get_user_model()
        matches = list(User.objects.filter(email__iexact=email)[:2])
        if len(matches) > 1:
            raise SignInRefused("ambiguous")
        if not matches:
            # The username is never shown; random, so it says nothing about
            # the person or their subject.
            return User.objects.create_user(f"sso-{secrets.token_hex(6)}", email=email)
        user = matches[0]
        if user.provider_identities.filter(issuer=settings.OIDC_ISSUER).exists():
            # Linked to another identity at this provider already.
            raise SignInRefused("ambiguous")
        return user
