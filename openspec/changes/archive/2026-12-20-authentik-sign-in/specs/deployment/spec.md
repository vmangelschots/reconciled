# Spec Delta

## ADDED Requirements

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
