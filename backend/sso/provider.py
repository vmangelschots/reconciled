"""Talking to the single sign-on provider. See openspec/specs/single-sign-on.

The provider's endpoints come from its discovery document, fetched on first
use and kept for the life of the process, so starting the backend never
waits on the provider. mozilla-django-oidc reads its settings through
`oidc_setting`, which serves those endpoints next to our own settings.
"""

import threading

import requests
from django.conf import settings
from django.urls import reverse

TIMEOUT = 10

_documents = {}
_lock = threading.Lock()

# The library's setting -> the discovery document's key.
_ENDPOINTS = {
    "OIDC_OP_AUTHORIZATION_ENDPOINT": "authorization_endpoint",
    "OIDC_OP_TOKEN_ENDPOINT": "token_endpoint",
    "OIDC_OP_USER_ENDPOINT": "userinfo_endpoint",
    "OIDC_OP_JWKS_ENDPOINT": "jwks_uri",
}


def discovery():
    """The provider's discovery document. Raises requests.RequestException
    or ValueError when it can't be had; nothing is cached then."""
    issuer = settings.OIDC_ISSUER
    with _lock:
        if issuer not in _documents:
            response = requests.get(f"{issuer}/.well-known/openid-configuration", timeout=TIMEOUT)
            response.raise_for_status()
            document = response.json()
            missing = [key for key in _ENDPOINTS.values() if not document.get(key)]
            if missing:
                raise ValueError(f"The provider's discovery document has no {', '.join(missing)}.")
            _documents[issuer] = document
        return _documents[issuer]


def forget_discovery():
    """For tests."""
    with _lock:
        _documents.clear()


def oidc_setting(attr, *default):
    if attr in _ENDPOINTS:
        return discovery()[_ENDPOINTS[attr]]
    ours = {
        "OIDC_RP_CLIENT_ID": settings.OIDC_CLIENT_ID,
        "OIDC_RP_CLIENT_SECRET": settings.OIDC_CLIENT_SECRET,
        "OIDC_RP_SIGN_ALGO": "RS256",
        "OIDC_RP_SCOPES": "openid email profile",
        "OIDC_TIMEOUT": TIMEOUT,
        "OIDC_USE_NONCE": True,
        "OIDC_USE_PKCE": True,
        "OIDC_AUTHENTICATION_CALLBACK_URL": "sso-callback",
    }
    if attr in ours:
        return ours[attr]
    return getattr(settings, attr, *default)


def callback_url(request):
    """The address the provider sends the browser back to. It must equal the
    redirect URI registered at the provider, so behind an ingress that ends
    TLS it has to say https even though the request reached Django as http."""
    url = request.build_absolute_uri(reverse("sso-callback"))
    if url.startswith("http://") and request.headers.get("X-Forwarded-Proto", "").split(",")[0].strip() == "https":
        url = "https://" + url.removeprefix("http://")
    return url
