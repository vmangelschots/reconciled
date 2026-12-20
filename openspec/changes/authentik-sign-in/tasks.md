# Tasks

## 1. Configuration and data model

- [x] 1.1 Add `mozilla-django-oidc` (pinned) to `backend/requirements.txt`; verify `pip install -r requirements.txt` succeeds and `python manage.py check` passes
- [x] 1.2 Read `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, `SSO_PROVIDER_NAME` and `FRONTEND_URL` in `config/settings.py`, derive `SSO_ENABLED`, and raise `ImproperlyConfigured` naming the missing values when only some are set; verify with tests for none, all and partial settings
- [x] 1.3 Create the `sso` app with `ProviderIdentity` (unique `(issuer, subject)` and `(user, issuer)`) and its migration; verify `makemigrations --check` is clean and a test shows the uniqueness constraints
- [x] 1.4 Register identities in Django admin (an inline on the User admin and a list where a link can be deleted); verify with an admin test that the operator sees and can delete a link and the login remains

## 2. Resolving a provider identity

- [x] 2.1 Fetch and cache the provider's discovery document and feed the `OIDC_OP_*` endpoints to the library through `get_settings`; verify with a test (HTTP mocked) that endpoints come from the document, that it is fetched once, and that a failed fetch is a failed sign-in, not an exception
- [x] 2.2 Implement the authentication backend: subject match, then one verified-email match (case-insensitive), then creation (`sso-<random hex>` username, email, unusable password); refuse unverified, ambiguous and deactivated logins with a reason on the request; refresh `display_name` on every sign-in; verify with tests for each spec scenario under "linked once", "matched by verified email", "creates a login" and "name stays current"

## 3. Sign-in routes

- [x] 3.1 Add the public `GET /api/auth/config/` returning `{"sso": null}` or `{"sso": {"name": ...}}`; verify with tests for both settings
- [x] 3.2 Add `GET /api/auth/sso/start/` (stores a relative `next` and an optional invite token in the session, then redirects to the provider) and answer 404 for both SSO routes when SSO is off; verify with tests that an absolute `next` is ignored and that the routes are 404 without settings
- [x] 3.3 Factor the join logic out of `AcceptInviteView` into a shared helper, with no behaviour change; verify the existing invite tests still pass
- [x] 3.4 Add `GET /api/auth/sso/callback/` subclassing the library's callback: on success join a pending invite (re-checked under lock) or use the last-used household, sign in, set the active household and redirect to `FRONTEND_URL + next`; otherwise redirect with `sso_error` (`failed`, `unverified`, `ambiguous`, `no-household`, or `invite-gone` to the invite page) without signing in; verify with tests (provider mocked) for each spec scenario under "Signing in through the provider" and "Joining through an invite"
- [x] 3.5 Return the display name as `name` from `/api/auth/me/` and for each member of `/api/household/`, and `has_password` for the signed-in user; verify with API tests for a password login and a provider-created login

## 4. Frontend

- [x] 4.1 Add `api/auth.js` with `getAuthConfig()`, show "Sign in with Authentik" on `LoginPage` when SSO is on (a link to `apiUrl("/api/auth/sso/start/?next=...")`), and show the spec's message for each `sso_error`; verify with `LoginPage` tests for SSO off (no button), on (button and href), and each error message
- [x] 4.2 Offer "Join with Authentik" on `InvitePage` when not signed in and SSO is on, and show `invite-gone` as the existing "no longer works" state; verify with `InvitePage` tests for SSO on and off and the error
- [x] 4.3 Show `name` in `HouseholdSection` members and in the `Layout` sidebar, and hide Change password when `has_password` is false; verify with component tests
- [x] 4.4 Run `npm test`, `npm run lint` and `npm run build` in `frontend/`; verify all pass

## 5. Deployment and docs

- [ ] 5.1 Add the SSO values commented out to `k8s/examples/secret.example.yaml`, and a single sign-on section to `k8s/README.md` (Authentik provider and application, redirect URI, scopes, checking `email_verified`, setting your login's email in admin first); verify kubeconform passes on `k8s/` and `k8s/test/` has no SSO values
- [x] 5.2 Document `FRONTEND_URL=http://localhost:5173` for local development where the backend's env is documented; verify the documented value matches the setting's name

## 6. Integration check

- [ ] 6.1 Run `python manage.py test` in `backend/` against Postgres; verify all pass
- [ ] 6.2 With the `run-reconciled` skill and no SSO settings, check that the sign-in page, invite page and Household section look as before and the demo login works; verify by screenshot at desktop and phone width
- [ ] 6.3 With SSO settings pointing at a test provider in Authentik, sign in with an existing login (matched by email), as a new person (no-household message), and through an invite; verify each lands as the spec says

## Workflow follow-up

- Work on branch `change/authentik-sign-in`, committing per task group (`Apply authentik-sign-in tasks X.Y-X.Z: ...`).
- Archive the change on its branch before the PR is merged.
