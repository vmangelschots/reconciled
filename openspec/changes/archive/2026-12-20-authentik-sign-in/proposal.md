# Proposal

## Why

The operator now runs Authentik and wants to sign in to Reconciled with it,
instead of keeping a separate username and password. It has to stay optional:
other members (who keep their password for now) and the public demo must work
exactly as they do today.

## What Changes

- An instance can be configured with an OpenID Connect provider (Authentik).
  Without that configuration nothing changes: no button, no extra routes, the
  sign-in page and password login as they are now.
- With it configured, the sign-in page offers "Sign in with Authentik" next to
  the username and password form, which stays.
- A first sign-in through Authentik links to a login by the provider's subject
  (`sub`), which is stored, so later sign-ins don't depend on the email or name:
  - if no login has that subject, a login whose email matches the provider's
    **verified** email (case-insensitive) is linked to it;
  - if no login has that email, a new login is created, with that email and no
    usable password. Like any login without a household, it can't reach budget
    data until the operator adds it or it accepts an invite.
  - if more than one login has that email, or the email isn't verified, sign-in
    is refused rather than guessed.
- Who may sign in through Authentik is decided in Authentik (its application
  bindings); Reconciled trusts what the provider returns.
- Password login stays on usernames. Existing logins get an email (needed for
  matching) through Django admin; there's no email field in Settings yet.
- The invite page offers "Join with Authentik": signing in there joins that
  household, also for a person Reconciled didn't know yet.
- A login linked to Authentik shows the provider's name, not its internal
  username, in the Household section and the sidebar. A login without a password
  isn't offered Change password.
- The operator sees and can remove Authentik links in Django admin.
- Access tokens and the MCP endpoint are unaffected: a token keeps working for a
  login however it signs in.

Out of scope: switching password login from usernames to email, an email field
in Settings, linking or unlinking Authentik by hand from Settings, signing out
of Authentik itself (single logout), forward-auth at the ingress, and providers
other than Authentik being tested (though nothing should be Authentik-specific
beyond the button's label).

## Capabilities

### New Capabilities

- `single-sign-on`: optional sign-in through an OpenID Connect provider,
  how a provider identity is linked to or creates a login, and what happens
  when it can't be.

### Modified Capabilities

- `households`: a login can also be created by a first sign-in through the
  provider (besides an invite or the operator); the sign-in page may offer the
  provider's button but still no form to create a login; provider-created
  logins show their name and get no Change password.
- `deployment`: the manifests take optional provider settings from the Secret,
  and an install without them signs in as before.
- `demo-environment`: the public demo runs without a provider configured, and
  its documented demo credentials keep working.

## Impact

- Backend: an OIDC client library (e.g. `mozilla-django-oidc`), a model or field
  for the provider subject on a user, settings read from environment variables,
  callback and sign-in routes under the API, sign-in page config exposed to the
  frontend, the households serializers (display name, password availability).
- Frontend: `LoginPage` (provider button when enabled), Household section in
  Settings (name display, Change password hidden).
- Deployment: `k8s/` example Secret and backend env; Authentik needs an OAuth2/
  OpenID provider with the app's callback URL. The demo manifests stay without
  these values.
- Tests: an instance without provider settings behaves as today; linking by
  subject, by verified email, creation, and the refusals.
