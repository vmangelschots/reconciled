# Deployment Specification

## Purpose

Describes how the app is checked, built, published and run beyond a
developer machine, so self-hosting needs only published images and
cluster manifests.

## Requirements

### Requirement: Pull requests are checked before merge
Every pull request and every push SHALL run the frontend's tests, lint and
production build, the backend's test suite against PostgreSQL, and a
build of both container images. Any failure SHALL fail the run.

#### Scenario: A failing test blocks the pull request
- **WHEN** a pull request breaks a backend test
- **THEN** the pipeline run for that pull request fails and reports
  which job failed

#### Scenario: Pull requests never publish images
- **WHEN** the pipeline runs for a pull request, including one from a fork
- **THEN** both images are built but none is pushed to the registry

### Requirement: Images are published from main and release tags
A push to `main` SHALL publish the frontend and backend images to the
GitHub Container Registry, tagged with the commit SHA and `latest`. A
`vX.Y.Z` tag SHALL publish them tagged `X.Y.Z` and `X.Y`. An image SHALL
only be published after all checks for that commit have passed.

#### Scenario: Merge to main publishes latest
- **WHEN** a commit lands on `main` and its checks pass
- **THEN** `ghcr.io/vmangelschots/reconciled-frontend` and
  `ghcr.io/vmangelschots/reconciled-backend` exist tagged with that
  commit's SHA and `latest`

#### Scenario: A release tag publishes a version
- **WHEN** the tag `v1.4.0` is pushed and its checks pass
- **THEN** both images are published tagged `1.4.0` and `1.4`

#### Scenario: Failed checks publish nothing
- **WHEN** a push to `main` fails a test
- **THEN** no image is pushed for that commit

### Requirement: The frontend calls the API on its own origin when configured to
When the frontend is built with `VITE_API_BASE_URL` set to an empty
string, it SHALL send every API request to the origin it was loaded from.
When the variable is unset, it SHALL keep using `http://localhost:8000`,
so local development is unchanged. Published images SHALL be built
same-origin.

#### Scenario: Published image works on any hostname
- **WHEN** the published frontend image is served at
  `https://budget.example.com`
- **THEN** its API requests go to `https://budget.example.com/api/...`

#### Scenario: Local development is unchanged
- **WHEN** the frontend is built or run with no `VITE_API_BASE_URL`
- **THEN** its API requests go to `http://localhost:8000/api/...`

### Requirement: Kubernetes deployment manifests
The repository SHALL provide plain Kubernetes manifests that, after the
hostname, image tag and secrets are filled in, run the whole app in one
namespace with `kubectl apply -f k8s/`. They SHALL include PostgreSQL
with persistent storage, the backend, the frontend, a scheduled bank sync,
and one HTTPS hostname that serves both the frontend and the API.

#### Scenario: Fresh install
- **WHEN** a user fills in the example Secret and the Ingress hostname,
  then applies the manifests to a cluster with an nginx ingress
  controller and cert-manager
- **THEN** the app becomes reachable over HTTPS at that hostname and the
  configured user can log in

#### Scenario: Data survives restarts
- **WHEN** the database and backend pods are deleted and recreated
- **THEN** previously entered accounts and transactions are still there

#### Scenario: Requests are routed by path
- **WHEN** a browser requests `/`, `/transactions`, `/api/...`,
  `/admin/...` or `/static/...` on the app's hostname
- **THEN** app pages are served by the frontend, and API, admin and
  static-file requests by the backend

#### Scenario: Scheduled sync without credentials
- **WHEN** the manifests are applied without Enable Banking credentials
- **THEN** the scheduled sync finishes successfully and does nothing

#### Scenario: Syncs don't overlap
- **WHEN** a scheduled sync is still running at the next scheduled time
- **THEN** no second one starts

### Requirement: Backend prepares the database before serving
Before serving traffic, the backend SHALL apply pending migrations, create the
configured app user if it doesn't exist yet, and make sure that user belongs to a
household. If Enable Banking values are still in the environment and the first
household has no credentials, it SHALL store them there once. It SHALL NOT
receive traffic until these have succeeded and it reports healthy.

#### Scenario: First start creates the user
- **WHEN** the backend starts against an empty database
- **THEN** migrations are applied, the user from the Secret is created in a first
  household, and only then does the pod become ready

#### Scenario: Restart keeps an existing user's password
- **WHEN** the backend restarts and the user already exists
- **THEN** the user is left unchanged, and the pod becomes ready

#### Scenario: Existing bank credentials carry over
- **WHEN** the backend starts with Enable Banking values in the environment, a
  working encryption key, and a first household without credentials
- **THEN** the values are stored for that household, and bank sync keeps working

#### Scenario: No encryption key
- **WHEN** the backend starts with Enable Banking values but no encryption key
- **THEN** it logs a clear error and the app serves, with bank sync shown as not
  set up

### Requirement: No secrets in the repository or images
Database credentials, the Django secret key, the app user's credentials and the
encryption keys for stored credentials SHALL come from a Kubernetes Secret at
runtime. The repository SHALL ship only an example Secret with placeholder values,
and no image SHALL contain real secrets.

#### Scenario: Example secret is clearly a placeholder
- **WHEN** a user looks at the shipped example Secret
- **THEN** every value is an obvious placeholder (e.g. `change-me`), and
  the README tells them to replace it before applying

### Requirement: Encryption keys can be rotated
The app SHALL accept several encryption keys, using the newest to write and all of
them to read, and the operator SHALL be able to re-encrypt stored credentials with
the newest key. The README SHALL say that database dumps don't hold the keys.

#### Scenario: Rotating the key
- **WHEN** the operator adds a new key and runs the rotation
- **THEN** every household's credentials still work, and the old key can be
  removed

### Requirement: CI stamps the version into published images
When the pipeline builds the images, it SHALL supply both with the same version,
commit and build time (see `app-version`), with no manual step. The version SHALL
match the image's commit tag: version `a1b2c3d` is in the image tagged
`sha-a1b2c3d`.

#### Scenario: Merge to main
- **WHEN** commit `a1b2c3d…` lands on `main` and its images are published
- **THEN** the images tagged `sha-a1b2c3d` and `latest` both report version
  `a1b2c3d`

#### Scenario: Release tag
- **WHEN** the tag `v1.4.0` is pushed and its images are published
- **THEN** the images tagged `1.4.0` and `1.4` report version `1.4.0`

### Requirement: The browser loads the newest frontend after a deploy
The frontend SHALL serve its entry page so that browsers revalidate it on every
load, while fingerprinted assets stay cacheable. Reloading the page after a deploy
SHALL load the new build.

#### Scenario: Reload after a deploy
- **WHEN** a user who had the app open reloads it after a new frontend image
  is running
- **THEN** the page runs the new build, and Settings shows its version

### Requirement: Published main images reach the demo environment automatically

After the pipeline publishes images for a push to `main`, the demo environment
SHALL roll them out without a manual step, starting within 15 minutes. It SHALL
apply pending migrations before the new version serves traffic and SHALL NOT
restart when `latest` has not changed. A production instance SHALL keep its
manual rollout.

#### Scenario: A merge reaches the demo environment
- **WHEN** commit `a1b2c3d…` lands on `main`, its checks pass and the images are
  published
- **THEN** within 15 minutes the demo backend and frontend report version
  `a1b2c3d`, with migrations applied first

#### Scenario: Nothing new means no restart
- **WHEN** the check runs and the published `latest` image is the one already
  running
- **THEN** the demo pods are left alone

#### Scenario: Production is not touched
- **WHEN** the demo environment rolls out a new image
- **THEN** no production pod is restarted or replaced

### Requirement: A failed demo rollout does not block later builds

When a rolled-out image does not become ready, the update job SHALL report the
failure, and a later published image SHALL be rolled out without an operator
resetting the environment first.

#### Scenario: A later build recovers the environment
- **WHEN** a broken build leaves the demo backend unready, and a newer image is
  published
- **THEN** the newer image is rolled out and the demo environment becomes ready
  again without manual intervention

#### Scenario: The failure is visible
- **WHEN** a rollout does not become ready within its timeout
- **THEN** the update job's status shows that the rollout failed and names the
  image it tried

### Requirement: Single sign-on is configured from the Secret
The manifests SHALL take single sign-on settings (the provider's issuer address,
the client id and the client secret) from the Secret, where the example Secret
SHALL show them commented out. An install without them SHALL start and sign in
exactly as before. An install with only some of them SHALL NOT start.

#### Scenario: Without provider settings
- **WHEN** the manifests are applied with a Secret that has no single sign-on
  values
- **THEN** the backend becomes ready and the configured user signs in with a
  password as before

#### Scenario: With provider settings
- **WHEN** the Secret holds the issuer, client id and client secret of an
  Authentik provider whose redirect address is the app's callback address
- **THEN** the sign-in page offers "Sign in with Authentik", and signing in there
  works

#### Scenario: Incomplete settings
- **WHEN** the Secret holds a client id but no client secret
- **THEN** the backend fails to start with a message naming the missing value

#### Scenario: The callback reaches the backend
- **WHEN** the provider redirects the browser back to the app's hostname
- **THEN** the request is routed to the backend without any change to the
  ingress paths
