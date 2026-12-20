"""Single sign-on routes. See openspec/specs/single-sign-on.

`StartView` sends the browser to the provider; `CallbackView` is where it
comes back, ending in a redirect to the frontend: to the page asked for, or
to the sign-in or invite page with an `sso_error`. Both are browser
navigations, not API calls, so they answer with redirects, never JSON.
"""

import logging
from urllib.parse import quote, urlencode

import requests
from django.conf import settings
from django.contrib.auth import login
from django.core.exceptions import SuspiciousOperation
from django.db import DatabaseError, transaction
from django.http import Http404, HttpResponseRedirect
from django.utils.crypto import get_random_string
from mozilla_django_oidc.utils import add_state_and_verifier_and_nonce_to_session, generate_code_challenge
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from households.membership import SESSION_KEY, last_used, memberships_of
from households.views import join_through, usable_invite

from .backend import ProviderBackend, SignInRefused
from .provider import callback_url, discovery, oidc_setting

log = logging.getLogger(__name__)

NEXT_KEY = "sso_next"
INVITE_KEY = "sso_invite"


class ConfigView(APIView):
    """What the sign-in and invite pages need to know before anyone signs in."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"sso": {"name": settings.SSO_PROVIDER_NAME} if settings.SSO_ENABLED else None})


def _safe_next(value):
    """Only a path on this site, so the round trip can't be used to send
    someone elsewhere."""
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/"


def _frontend(path):
    return HttpResponseRedirect(f"{settings.FRONTEND_URL}{path}")


def _refused(reason):
    return _frontend(f"/login?{urlencode({'sso_error': reason})}")


def _require_sso():
    if not settings.SSO_ENABLED:
        raise Http404


class OpenView(APIView):
    """Reached by a signed-out browser, before any session exists."""

    permission_classes = [AllowAny]
    authentication_classes = []


class StartView(OpenView):
    def get(self, request):
        _require_sso()
        return _start(request)


class CallbackView(OpenView):
    def get(self, request):
        _require_sso()
        return _callback(request)


def _start(request):
    try:
        endpoint = discovery()["authorization_endpoint"]
    except (requests.RequestException, ValueError):
        log.exception("Couldn't read the single sign-on provider's discovery document.")
        return _refused("failed")

    state = get_random_string(32)
    verifier = get_random_string(64)
    params = {
        "response_type": "code",
        "scope": oidc_setting("OIDC_RP_SCOPES"),
        "client_id": settings.OIDC_CLIENT_ID,
        "redirect_uri": callback_url(request),
        "state": state,
        "nonce": get_random_string(32),
        "code_challenge": generate_code_challenge(verifier, "S256"),
        "code_challenge_method": "S256",
    }
    add_state_and_verifier_and_nonce_to_session(request, state, params, verifier)
    request.session[NEXT_KEY] = _safe_next(request.GET.get("next"))
    if request.GET.get("invite"):
        request.session[INVITE_KEY] = request.GET["invite"]
    else:
        request.session.pop(INVITE_KEY, None)
    return HttpResponseRedirect(f"{endpoint}?{urlencode(params)}")


def _callback(request):
    next_url = request.session.pop(NEXT_KEY, "/")
    invite_token = request.session.pop(INVITE_KEY, None)
    # One use per state, whatever happens next.
    states = request.session.get("oidc_states") or {}
    entry = states.pop(request.GET.get("state", ""), None)
    request.session.modified = True

    if request.GET.get("error") or not request.GET.get("code") or entry is None:
        return _refused("failed")
    try:
        user = ProviderBackend().authenticate(request, nonce=entry["nonce"], code_verifier=entry.get("code_verifier"))
    except SignInRefused as refused:
        return _refused(refused.reason)
    except (SuspiciousOperation, requests.RequestException, ValueError, KeyError, DatabaseError):
        log.exception("Single sign-on failed.")
        return _refused("failed")
    if user is None or not user.is_active:
        return _refused("failed")

    if invite_token:
        with transaction.atomic():
            invite = usable_invite(invite_token, lock=True)
            if invite is None:
                return _frontend(f"/invite/{quote(invite_token, safe='')}?sso_error=invite-gone")
            if not memberships_of(user).filter(household=invite.household).exists():
                join_through(invite, user)
            household_id = invite.household_id
    else:
        membership = last_used(user)
        if membership is None:
            return _refused("no-household")
        household_id = membership.household_id

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session[SESSION_KEY] = household_id
    return _frontend(next_url)
