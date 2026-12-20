"""Logins linked to a single sign-on provider. See openspec/specs/single-sign-on."""

from django.conf import settings
from django.db import models


class ProviderIdentity(models.Model):
    """A provider's identity (issuer + subject), linked to one login. The
    subject is what identifies someone from then on, so a changed email or
    name at the provider keeps the same login."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="provider_identities")
    issuer = models.CharField(max_length=255)
    subject = models.CharField(max_length=255)
    # The provider's `name` claim, refreshed on every sign-in.
    display_name = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_sign_in_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "provider identity"
        verbose_name_plural = "provider identities"
        constraints = [
            models.UniqueConstraint(fields=["issuer", "subject"], name="one_login_per_provider_identity"),
            models.UniqueConstraint(fields=["user", "issuer"], name="one_provider_identity_per_login"),
        ]

    def __str__(self):
        return f"{self.display_name or self.subject} ({self.user})"


def display_name(user):
    """What the app calls a login: the provider's name when it's linked and
    has one, else the username."""
    for identity in user.provider_identities.all():
        if identity.display_name:
            return identity.display_name
    return user.username
