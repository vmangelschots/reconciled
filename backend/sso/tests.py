"""Single sign-on. See openspec/specs/single-sign-on.

A fake provider stands in for Authentik: it serves a discovery document and
JWKS, and signs real RS256 ID tokens, so the library's token checks run as
they would against the real thing.
"""

import json
from unittest import mock
from urllib.parse import parse_qs, urlparse

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from config.settings import _sso_settings
from households.models import Household, Invite, Membership

from .models import ProviderIdentity
from .provider import forget_discovery

User = get_user_model()

ISSUER = "https://auth.example.org/application/o/reconciled"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWK = {**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key())), "kid": "k1", "alg": "RS256"}
DISCOVERY = {
    "issuer": f"{ISSUER}/",
    "authorization_endpoint": "https://auth.example.org/application/o/authorize/",
    "token_endpoint": "https://auth.example.org/application/o/token/",
    "userinfo_endpoint": "https://auth.example.org/application/o/userinfo/",
    "jwks_uri": f"{ISSUER}/jwks/",
}

SSO_ON = override_settings(
    SSO_ENABLED=True,
    OIDC_ISSUER=ISSUER,
    OIDC_CLIENT_ID="reconciled",
    OIDC_CLIENT_SECRET="client-secret",
    SSO_PROVIDER_NAME="Authentik",
    FRONTEND_URL="",
)
SSO_OFF = override_settings(SSO_ENABLED=False, OIDC_ISSUER="", OIDC_CLIENT_ID="", OIDC_CLIENT_SECRET="")
STATIC = override_settings(STORAGES={"staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}})


class Reply:
    def __init__(self, body, status=200):
        self.body = body
        self.status_code = status
        self.headers = {"content-type": "application/json"}
        self.text = json.dumps(body)
        self.url = "https://auth.example.org"

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"{self.status_code}", response=self)


class FakeProvider:
    """Answers the backend's HTTP calls. `claims` is what userinfo returns
    (besides `sub`); `token` overrides ID token fields."""

    def __init__(self, sub="subject-1", claims=None, token=None):
        self.sub = sub
        self.claims = claims or {}
        self.token = token or {}
        self.nonce = None
        self.discovery_calls = 0
        self.redirect_uris = []

    def get(self, url, **kwargs):
        if url == f"{ISSUER}/.well-known/openid-configuration":
            self.discovery_calls += 1
            return Reply(DISCOVERY)
        if url == DISCOVERY["jwks_uri"]:
            return Reply({"keys": [JWK]})
        if url == DISCOVERY["userinfo_endpoint"]:
            return Reply({"sub": self.sub, **self.claims})
        raise AssertionError(f"unexpected GET {url}")

    def post(self, url, data=None, **kwargs):
        assert url == DISCOVERY["token_endpoint"], url
        assert data["code"] == "the-code"
        assert data["code_verifier"]
        self.redirect_uris.append(data["redirect_uri"])
        now = int(timezone.now().timestamp())
        claims = {
            "iss": f"{ISSUER}/",
            "aud": "reconciled",
            "sub": self.sub,
            "nonce": self.nonce,
            "iat": now,
            "exp": now + 300,
            **self.token,
        }
        id_token = jwt.encode(claims, KEY, algorithm="RS256", headers={"kid": "k1"})
        return Reply({"id_token": id_token, "access_token": "access", "token_type": "Bearer"})


def verified(email, name=None):
    claims = {"email": email, "email_verified": True}
    if name:
        claims["name"] = name
    return claims


@SSO_ON
class Base(TestCase):
    def setUp(self):
        forget_discovery()
        self.addCleanup(forget_discovery)
        self.client = APIClient()
        self.provider = FakeProvider()
        for name in ("get", "post"):
            patcher = mock.patch(f"requests.{name}", getattr(self.provider, name))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.household = Household.objects.create(name="The Peeters household")

    def start(self, **params):
        response = self.client.get(reverse("sso-start"), params)
        self.assertEqual(response.status_code, 302)
        query = parse_qs(urlparse(response["Location"]).query)
        self.provider.nonce = query["nonce"][0]
        return query

    def sign_in(self, claims=None, **params):
        if claims is not None:
            self.provider.claims = claims
        query = self.start(**params)
        return self.client.get(reverse("sso-callback"), {"code": "the-code", "state": query["state"][0]})

    def assert_refused(self, response, reason):
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], f"/login?sso_error={reason}")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def assert_signed_in_as(self, response, user, location="/"):
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], location)
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["username"], user.username)
        return me.data

    def member(self, username, email="", **kwargs):
        user = User.objects.create_user(username, email=email, password="correct horse battery", **kwargs)
        Membership.objects.create(user=user, household=self.household)
        return user

    def link(self, user, subject="subject-1"):
        return ProviderIdentity.objects.create(user=user, issuer=ISSUER, subject=subject)


class SettingsTests(TestCase):
    def test_none_set_is_off(self):
        sso = _sso_settings({})
        self.assertFalse(sso["SSO_ENABLED"])
        self.assertEqual(sso["SSO_PROVIDER_NAME"], "Authentik")

    def test_all_set_is_on(self):
        sso = _sso_settings(
            {"OIDC_ISSUER": f"{ISSUER}/", "OIDC_CLIENT_ID": "id", "OIDC_CLIENT_SECRET": "s", "SSO_PROVIDER_NAME": "Auth"}
        )
        self.assertTrue(sso["SSO_ENABLED"])
        self.assertEqual(sso["OIDC_ISSUER"], ISSUER)
        self.assertEqual(sso["SSO_PROVIDER_NAME"], "Auth")

    def test_some_set_fails_naming_what_is_missing(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "needs OIDC_CLIENT_SECRET too"):
            _sso_settings({"OIDC_ISSUER": ISSUER, "OIDC_CLIENT_ID": "id"})
        with self.assertRaisesMessage(ImproperlyConfigured, "needs OIDC_ISSUER, OIDC_CLIENT_SECRET too"):
            _sso_settings({"OIDC_CLIENT_ID": "id", "OIDC_CLIENT_SECRET": " "})


class ModelTests(TestCase):
    def test_one_login_per_identity_and_one_identity_per_login(self):
        an = User.objects.create_user("an")
        bart = User.objects.create_user("bart")
        ProviderIdentity.objects.create(user=an, issuer=ISSUER, subject="s1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProviderIdentity.objects.create(user=bart, issuer=ISSUER, subject="s1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProviderIdentity.objects.create(user=an, issuer=ISSUER, subject="s2")
        ProviderIdentity.objects.create(user=an, issuer="https://other.example.org", subject="s1")


class ConfigTests(TestCase):
    @SSO_OFF
    def test_off(self):
        self.assertEqual(APIClient().get("/api/auth/config/").json(), {"sso": None})

    @SSO_ON
    def test_on(self):
        self.assertEqual(APIClient().get("/api/auth/config/").json(), {"sso": {"name": "Authentik"}})

    @SSO_OFF
    def test_sso_routes_are_not_found_when_off(self):
        api = APIClient()
        self.assertEqual(api.get(reverse("sso-start")).status_code, 404)
        self.assertEqual(api.get(reverse("sso-callback"), {"code": "c", "state": "s"}).status_code, 404)

    @SSO_OFF
    def test_password_sign_in_unchanged_when_off(self):
        user = User.objects.create_user("an", password="correct horse battery")
        Membership.objects.create(user=user, household=Household.objects.create(name="H"))
        api = APIClient()
        response = api.post("/api/auth/login/", {"username": "an", "password": "correct horse battery"})
        self.assertEqual(response.status_code, 200)


class StartTests(Base):
    def test_sends_the_browser_to_the_provider(self):
        response = self.client.get(reverse("sso-start"))
        url = urlparse(response["Location"])
        self.assertEqual(f"{url.scheme}://{url.netloc}{url.path}", DISCOVERY["authorization_endpoint"])
        query = parse_qs(url.query)
        self.assertEqual(query["client_id"], ["reconciled"])
        self.assertEqual(query["scope"], ["openid email profile"])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["redirect_uri"], ["http://testserver/api/auth/sso/callback/"])

    def test_the_callback_address_says_https_behind_a_tls_ingress(self):
        response = self.client.get(reverse("sso-start"), HTTP_X_FORWARDED_PROTO="https")
        query = parse_qs(urlparse(response["Location"]).query)
        self.assertEqual(query["redirect_uri"], ["https://testserver/api/auth/sso/callback/"])

    def test_endpoints_come_from_discovery_once(self):
        self.start()
        self.start()
        self.assertEqual(self.provider.discovery_calls, 1)

    def test_a_provider_that_cant_be_reached_is_a_failed_sign_in(self):
        import requests

        with mock.patch("requests.get", side_effect=requests.ConnectionError("down")), self.assertLogs("sso.views", "ERROR"):
            response = self.client.get(reverse("sso-start"))
        self.assert_refused(response, "failed")


class SignInTests(Base):
    def test_a_linked_login_signs_in_to_its_last_used_household(self):
        an = self.member("an")
        self.link(an)
        me = self.assert_signed_in_as(self.sign_in(verified("an@example.org")), an)
        self.assertEqual(me["household"]["name"], "The Peeters household")

    def test_returns_to_the_page_asked_for(self):
        self.link(self.member("an"))
        response = self.sign_in(verified("an@example.org"), next="/budgets?month=2026-12")
        self.assertEqual(response["Location"], "/budgets?month=2026-12")

    def test_another_site_is_never_a_destination(self):
        self.link(self.member("an"))
        for target in ("https://evil.example.org/", "//evil.example.org/", "/\\evil.example.org"):
            with self.subTest(target=target):
                self.client.logout()
                self.assertEqual(self.sign_in(verified("an@example.org"), next=target)["Location"], "/")

    @override_settings(FRONTEND_URL="http://localhost:5173")
    def test_development_returns_to_the_vite_server(self):
        self.link(self.member("an"))
        self.assertEqual(self.sign_in(verified("an@example.org"))["Location"], "http://localhost:5173/")

    def test_the_redirect_uri_is_sent_with_the_code(self):
        self.link(self.member("an"))
        self.sign_in(verified("an@example.org"))
        self.assertEqual(self.provider.redirect_uris, ["http://testserver/api/auth/sso/callback/"])

    def test_email_changed_at_the_provider(self):
        an = self.member("an", email="an@example.org")
        self.link(an)
        self.assert_signed_in_as(self.sign_in(verified("an.peeters@example.net")), an)

    def test_provider_denies_access(self):
        query = self.start()
        response = self.client.get(reverse("sso-callback"), {"error": "access_denied", "state": query["state"][0]})
        self.assert_refused(response, "failed")

    def test_a_state_the_session_never_issued(self):
        self.link(self.member("an"))
        self.start()
        response = self.client.get(reverse("sso-callback"), {"code": "the-code", "state": "forged"})
        self.assert_refused(response, "failed")

    def test_a_state_works_once(self):
        self.link(self.member("an"))
        query = self.start()
        params = {"code": "the-code", "state": query["state"][0]}
        self.assertEqual(self.client.get(reverse("sso-callback"), params)["Location"], "/")
        self.client.logout()
        self.assert_refused(self.client.get(reverse("sso-callback"), params), "failed")

    def test_a_token_for_another_client(self):
        self.link(self.member("an"))
        self.provider.token = {"aud": "someone-else"}
        with self.assertLogs("sso.views", "ERROR"):
            self.assert_refused(self.sign_in(verified("an@example.org")), "failed")

    def test_a_token_from_another_issuer(self):
        self.link(self.member("an"))
        self.provider.token = {"iss": "https://evil.example.org/"}
        with self.assertLogs("sso.views", "ERROR"):
            self.assert_refused(self.sign_in(verified("an@example.org")), "failed")

    def test_a_token_with_the_wrong_nonce(self):
        self.link(self.member("an"))
        self.provider.token = {"nonce": "replayed"}
        with self.assertLogs("sso.views", "ERROR"):
            self.assert_refused(self.sign_in(verified("an@example.org")), "failed")

    def test_a_deactivated_login(self):
        self.link(self.member("an", is_active=False))
        self.assert_refused(self.sign_in(verified("an@example.org")), "failed")

    def test_without_a_household(self):
        self.link(User.objects.create_user("an"))
        self.assert_refused(self.sign_in(verified("an@example.org")), "no-household")


class MatchingTests(Base):
    def test_one_login_with_the_verified_email_is_linked(self):
        an = self.member("an", email="an.peeters@example.org")
        self.assert_signed_in_as(self.sign_in(verified("An.Peeters@example.org")), an)
        identity = ProviderIdentity.objects.get()
        self.assertEqual((identity.user, identity.issuer, identity.subject), (an, ISSUER, "subject-1"))
        an.refresh_from_db()
        self.assertTrue(an.check_password("correct horse battery"))

    def test_an_unverified_email_links_and_creates_nothing(self):
        self.member("an", email="an@example.org")
        for claims in ({"email": "an@example.org", "email_verified": False}, {"email": "an@example.org"}, {}):
            with self.subTest(claims=claims):
                self.assert_refused(self.sign_in(claims), "unverified")
        self.assertFalse(ProviderIdentity.objects.exists())
        self.assertEqual(User.objects.count(), 1)

    def test_two_logins_with_the_email(self):
        self.member("an", email="an@example.org")
        self.member("an2", email="AN@example.org")
        self.assert_refused(self.sign_in(verified("an@example.org")), "ambiguous")
        self.assertFalse(ProviderIdentity.objects.exists())

    def test_a_login_already_linked_to_another_identity(self):
        an = self.member("an", email="an@example.org")
        self.link(an, subject="someone-else")
        self.assert_refused(self.sign_in(verified("an@example.org")), "ambiguous")
        self.assertEqual(ProviderIdentity.objects.count(), 1)

    def test_an_unknown_person_gets_a_login_without_a_household(self):
        self.assert_refused(self.sign_in(verified("new@example.org", name="Nieuw Persoon")), "no-household")
        identity = ProviderIdentity.objects.select_related("user").get()
        user = identity.user
        self.assertEqual(user.email, "new@example.org")
        self.assertRegex(user.username, r"^sso-[0-9a-f]{12}$")
        self.assertFalse(user.has_usable_password())
        self.assertEqual(identity.display_name, "Nieuw Persoon")
        self.assertFalse(Membership.objects.filter(user=user).exists())

    def test_the_second_sign_in_of_a_new_person_uses_the_same_login(self):
        self.sign_in(verified("new@example.org"))
        self.sign_in(verified("new@example.org"))
        self.assertEqual(User.objects.filter(email="new@example.org").count(), 1)

    def test_the_name_stays_current(self):
        an = self.member("an")
        self.link(an)
        self.sign_in(verified("an@example.org", name="An Peeters"))
        self.client.logout()
        me = self.assert_signed_in_as(self.sign_in(verified("an@example.org", name="An Janssens")), an)
        self.assertEqual(me["name"], "An Janssens")

    def test_no_name_keeps_the_last_one(self):
        an = self.member("an")
        ProviderIdentity.objects.create(user=an, issuer=ISSUER, subject="subject-1", display_name="An Peeters")
        me = self.assert_signed_in_as(self.sign_in(verified("an@example.org")), an)
        self.assertEqual(me["name"], "An Peeters")

    def test_after_unlinking_the_email_matches_again(self):
        an = self.member("an", email="an@example.org")
        self.link(an, subject="old-subject")
        ProviderIdentity.objects.all().delete()
        self.assert_signed_in_as(self.sign_in(verified("an@example.org")), an)
        self.assertEqual(ProviderIdentity.objects.get().subject, "subject-1")


class InviteTests(Base):
    def invite(self):
        return Invite.issue(self.household, None)

    def test_a_new_person_joins_through_an_invite(self):
        invite, token = self.invite()
        response = self.sign_in(verified("new@example.org", name="Nieuw Persoon"), invite=token)
        user = User.objects.get(email="new@example.org")
        me = self.assert_signed_in_as(response, user)
        self.assertEqual(me["household"]["name"], "The Peeters household")
        invite.refresh_from_db()
        self.assertEqual(invite.used_by, user)

    def test_an_existing_login_joins_and_keeps_its_households(self):
        other = Household.objects.create(name="The Janssens household")
        an = User.objects.create_user("an")
        Membership.objects.create(user=an, household=other)
        self.link(an)
        _, token = self.invite()
        me = self.assert_signed_in_as(self.sign_in(verified("an@example.org"), invite=token), an)
        self.assertEqual(me["household"]["name"], "The Peeters household")
        self.assertEqual(len(me["households"]), 2)

    def test_already_a_member_signs_in_and_the_link_still_works(self):
        an = self.member("an")
        self.link(an)
        invite, token = self.invite()
        self.assert_signed_in_as(self.sign_in(verified("an@example.org"), invite=token), an)
        invite.refresh_from_db()
        self.assertIsNone(invite.used_at)

    def test_the_invite_stopped_working_meanwhile(self):
        invite, token = self.invite()
        query = self.start(invite=token)
        invite.revoked_at = timezone.now()
        invite.save()
        self.provider.claims = verified("new@example.org")
        response = self.client.get(reverse("sso-callback"), {"code": "the-code", "state": query["state"][0]})
        self.assertEqual(response["Location"], f"/invite/{token}?sso_error=invite-gone")
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.assertFalse(Membership.objects.filter(user__email="new@example.org").exists())

    def test_a_refused_sign_in_through_an_invite_joins_nothing(self):
        invite, token = self.invite()
        self.assert_refused(self.sign_in({"email": "new@example.org"}, invite=token), "unverified")
        invite.refresh_from_db()
        self.assertIsNone(invite.used_at)


class DisplayTests(Base):
    def test_me_and_members_show_the_provider_name(self):
        an = self.member("an")
        ProviderIdentity.objects.create(user=an, issuer=ISSUER, subject="s", display_name="An Peeters")
        self.member("bart")
        api = APIClient()
        api.force_login(an)
        self.assertEqual(api.get("/api/auth/me/").data["name"], "An Peeters")
        household = api.get("/api/household/").data
        self.assertEqual(
            [(m["name"], m["you"]) for m in household["members"]], [("An Peeters", True), ("bart", False)]
        )
        self.assertTrue(household["has_password"])

    def test_the_invite_page_names_a_signed_in_provider_login(self):
        an = self.member("an")
        ProviderIdentity.objects.create(user=an, issuer=ISSUER, subject="s", display_name="An Peeters")
        _, token = Invite.issue(Household.objects.create(name="The Janssens household"))
        api = APIClient()
        api.force_login(an)
        self.assertEqual(api.get(f"/api/invites/{token}/").data["signed_in_as"], "An Peeters")

    def test_a_login_without_a_password(self):
        user = User.objects.create_user("sso-0123456789ab")
        Membership.objects.create(user=user, household=self.household)
        api = APIClient()
        api.force_login(user)
        self.assertFalse(api.get("/api/household/").data["has_password"])


@STATIC
class AdminTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_superuser("operator", password="x")
        self.client.force_login(self.operator)
        self.an = User.objects.create_user("an", email="an@example.org")
        self.identity = ProviderIdentity.objects.create(
            user=self.an, issuer=ISSUER, subject="subject-1", display_name="An Peeters"
        )

    def test_the_link_shows_on_the_login(self):
        page = self.client.get(reverse("admin:auth_user_change", args=[self.an.pk]))
        self.assertContains(page, "subject-1")
        self.assertContains(page, "An Peeters")

    def test_the_operator_removes_a_link_and_the_login_stays(self):
        response = self.client.post(
            reverse("admin:sso_provideridentity_delete", args=[self.identity.pk]), {"post": "yes"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(ProviderIdentity.objects.exists())
        self.assertTrue(User.objects.filter(pk=self.an.pk).exists())

    def test_links_arent_made_by_hand(self):
        self.assertEqual(self.client.get(reverse("admin:sso_provideridentity_add")).status_code, 403)
        page = self.client.get(reverse("admin:sso_provideridentity_changelist"))
        self.assertNotContains(page, reverse("admin:sso_provideridentity_add"))
