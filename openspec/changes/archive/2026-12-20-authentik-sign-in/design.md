# Design

## Context

See proposal.md for why. Today sign-in is a session login (`POST /api/auth/login/`
in `core/views.py`) against Django's default `auth.User`. The frontend is a
separate origin in development (Vite on :5173, API on :8000) and same-origin
in production, where the ingress routes `/api`, `/admin`, `/mcp` and `/static`
to the backend. Logins come from invites (`households/views.py`), Django admin
or `bootstrap_user`. Users have no email today. The public demo is deployed
from its own manifests in `k8s/test/`, which never get provider settings.

## Goals / Non-Goals

**Goals:**
- Standard OpenID Connect authorization-code flow against Authentik, done by a
  maintained library, not hand-rolled token handling.
- Zero behavioural or routing difference for an instance without settings.
- Reuse the existing household and invite rules: the same "no household"
  refusal, the same invite validity checks.

**Non-Goals:**
- No custom user model, no change to password login or usernames.
- No refresh of provider tokens and no session tied to the provider's session:
  after the callback, the Django session alone decides who is signed in.
- No single logout: signing out ends the Reconciled session only.

## Decisions

### OIDC library: mozilla-django-oidc
Its authentication backend does the code exchange and the ID token signature,
expiry and nonce checks (RS256 against the provider's JWKS), and is meant to be
subclassed for user lookup. The subclass adds the issuer and audience checks
the library leaves out. Its session helpers keep state, nonce and PKCE
verifier per sign-in.

Its request and callback views are not used. They log in through
`AUTHENTICATION_BACKENDS`, and putting the provider backend there would have
every password sign-in build it, and so fetch discovery. They also build the
callback address from `request.is_secure()`, which says http behind the
TLS-ending ingress. Reconciled's own start and callback views (open DRF
views, like the other public routes) call the backend directly, send
`X-Forwarded-Proto`-aware callback addresses, and sign in through
`ModelBackend`.

- *django-allauth*: brings its own account, email and sign-up flows, which
  clash with invite-only logins and would mostly be switched off.
- *Authlib*: fine, but needs more glue for the Django views and backend.
- *By hand with PyJWT + httpx* (both already installed): too easy to get a
  security detail wrong for a small saving.

### Configuration: issuer + client, endpoints from discovery
Settings read `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` and an
optional `SSO_PROVIDER_NAME` (default "Authentik", used for the button label and
messages). Either all three required values are set or none. With some set,
settings raise `ImproperlyConfigured` naming the missing ones, so the init
container fails and the pod never gets ready. `SSO_ENABLED` is derived.

The library wants explicit endpoint settings. Rather than four more env vars,
the backend subclass overrides `get_settings` so the `OIDC_OP_*` values come from
`<issuer>/.well-known/openid-configuration`, fetched on first use and cached in
the process. Startup never calls Authentik. A failed fetch is a failed sign-in
("didn't work, try again"), not a crash. Scopes: `openid email profile`.

### Links in a new `sso` app: `ProviderIdentity`
`ProviderIdentity(user → auth.User, issuer, subject, display_name, created_at,
last_sign_in_at)`, unique on `(issuer, subject)` and on `(user, issuer)`. It is
a separate model because `auth.User` stays the default model, and a later
second provider (or a changed issuer) needs no schema change. `display_name`
holds the provider's `name` claim and is refreshed on every sign-in.

A user's *display name* is their identity's `display_name` when there is one,
else their username. `/api/auth/me/` and the household members list return it
as `name`, and the sidebar and Household section show it. The existing
`username` field stays in the responses.

Django admin: an inline on the User admin and a list of identities, where the
operator can delete a link. Identities aren't household data, so backups don't
include them, just as they don't include logins.

### Resolving a login (backend subclass)
On the verified claims:
1. An identity with `(issuer, sub)` → its user.
2. Else, if `email_verified` is true: users with `email__iexact` = email. Exactly
   one → link it. More than one → refuse (`ambiguous`).
3. Else, if verified and no match → create a user: username `sso-<12 random hex>`
   (never shown, doesn't leak the subject), the email, `set_unusable_password()`,
   and link it.
4. Not verified → refuse (`unverified`).

`is_active=False` users are refused by the backend as Django does for passwords.
The reason for a refusal is put on the request so the callback can report it.

### Routes and callback behaviour
All under `/api/auth/`, so the ingress needs no change:
- `GET /api/auth/config/`: public, always present: `{"sso": null}` or
  `{"sso": {"name": "Authentik"}}`. The sign-in and invite pages read it.
- `GET /api/auth/sso/start/?next=<path>&invite=<token>`: stores `next` (only
  if it's a relative path, to avoid an open redirect) and the invite token in
  the session, then redirects to the provider.
- `GET /api/auth/sso/callback/`: the provider's redirect URI.

Both SSO routes answer 404 when SSO isn't configured. They are checked at
request time, not by conditional URL patterns, so tests can switch settings.

On success, the callback view does the household part before signing in:
- With an invite in the session: re-check it's usable, under the same lock as
  `AcceptInviteView`, and join it. That join logic is factored out of
  `AcceptInviteView` and shared. Then sign in with that household active. If the
  invite is no longer usable → `/invite/<token>?sso_error=invite-gone`, not
  signed in.
- Otherwise `last_used(user)`. None → `/login?sso_error=no-household`, not
  signed in. Else `login()` and set `SESSION_KEY`, as in `LoginView`.
- Redirect to `FRONTEND_URL + next` (default `next` = `/`).

On failure → `FRONTEND_URL + /login?sso_error=<failed|unverified|ambiguous>`.
`FRONTEND_URL` defaults to empty (same origin, as in production). Development
sets it to `http://localhost:5173`.

The session cookie survives the round trip: the callback is a top-level GET, so
`SameSite=Lax` cookies are sent. In development, cookies ignore the port, so
:5173 and :8000 share them, as password login already relies on.

### Frontend
- A new `api/auth.js` with `getAuthConfig()`. `LoginPage` shows a full-width secondary
  "Sign in with Authentik" link (a plain `<a href={apiUrl(...)}>`, not fetch,
  since it is a browser redirect) below the form, and maps `sso_error` to the
  spec's messages.
- `InvitePage`, when not signed in and SSO is on, offers "Join with Authentik"
  next to the existing choices, linking to start with `invite` and
  `next=/`, and shows `invite-gone` as the existing "no longer works" state.
- `HouseholdSection` lists `member.name` and hides Change password when
  `/api/household/` says `has_password: false` (from `has_usable_password()`).
  The sidebar in `Layout` shows `user.name`.

## Risks / Trade-offs

- [Authentik sends `email_verified: false`, which some versions do by default] →
  The deployment README explains how to check the claim, and how to add a scope
  mapping that returns `email_verified: true` for emails Authentik manages. Until
  then, sign-ins are refused, never wrongly linked.
- [The operator signs in through Authentik before giving their existing login an
  email → a second, empty login is created and linked] → The README's steps put
  "set your email in Django admin" first. If it happens anyway: delete the stray
  login in admin (which removes its link) and sign in again.
- [Trusting the email: anyone who can get a verified email of an existing login
  into Authentik takes over that login] → Acceptable because the operator runs
  Authentik. The application binding limits who reaches Reconciled at all.
- [Provider session outlives sign-out: after Sign out, the button signs straight
  back in without a prompt] → Accepted, since single logout is out of scope.
- [New dependency (`mozilla-django-oidc`, which pulls in `requests`)]
  → Pinned in `requirements.txt` like the rest, and only used when configured.

## Migration Plan

1. Deploy with no SSO values: only the `sso` migration (an empty table) and the
   `/api/auth/config/` route are new. Production and the demo behave as before.
2. In Authentik: create an OAuth2/OpenID provider (confidential client, redirect
   URI `https://<host>/api/auth/sso/callback/`, scopes openid/email/profile)
   and an application with a binding for who may use Reconciled.
3. In Django admin, give your existing login the email it has in Authentik.
4. Add `OIDC_ISSUER`, `OIDC_CLIENT_ID` and `OIDC_CLIENT_SECRET` to the
   production Secret and restart the backend.

Rollback: remove the three values and restart. Identities stay in the table,
unused, and password logins are unaffected.
