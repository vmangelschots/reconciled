# single-sign-on Specification

## Purpose
Lets an instance optionally accept sign-in through an OpenID Connect provider
such as Authentik, next to username and password, and defines how a provider
identity is linked to a login or creates one.

## Requirements

### Requirement: Single sign-on is optional per instance
An instance SHALL offer sign-in through a provider only when the operator has
configured one. Without that configuration the sign-in page, password login and
every route SHALL behave exactly as without this feature. With it, password
login SHALL keep working for every login that has a password.

#### Scenario: No provider configured
- **WHEN** someone opens the sign-in page of an instance without provider
  settings
- **THEN** the page shows only the username and password form and the invite
  hint, and the provider's sign-in route is not found

#### Scenario: Provider configured
- **WHEN** someone opens the sign-in page of an instance with Authentik
  configured
- **THEN** the page shows "Sign in with Authentik" next to the username and
  password form

#### Scenario: Password login next to the provider
- **WHEN** a login with a password signs in with username and password on an
  instance with a provider configured
- **THEN** they are signed in as before

### Requirement: Signing in through the provider
Choosing the provider's button SHALL send the browser to the provider and, once
the provider confirms who they are, back to the app signed in, at the page they
first asked for or at the start page. The rules for a login without a household
SHALL apply as for password login.

#### Scenario: A linked login
- **WHEN** a person whose provider identity is linked to a login with a
  household signs in at the provider
- **THEN** they return to the app signed in to their last-used household

#### Scenario: Without a household
- **WHEN** the login that a provider identity resolves to has no household
- **THEN** they are not signed in, and the sign-in page says "This login isn't
  part of a household yet. Ask the person who runs Reconciled to add you."

#### Scenario: The provider refuses or the round trip fails
- **WHEN** the provider denies access, or the answer from the provider can't be
  verified
- **THEN** they are not signed in, and the sign-in page says "Signing in with
  Authentik didn't work. Try again."

#### Scenario: A deactivated login
- **WHEN** a provider identity resolves to a login that has been deactivated
- **THEN** they are not signed in

### Requirement: A provider identity is linked once and then by its subject
A login SHALL be linked to at most one identity per provider, identified by the
provider's subject. A sign-in with a linked subject SHALL use that login, even if
the provider's email or name changed since.

#### Scenario: Email changed at the provider
- **WHEN** a linked person changes their email in Authentik and signs in again
- **THEN** they are signed in to the same login

### Requirement: An unlinked identity is matched by verified email
A sign-in whose subject isn't linked SHALL link to the one login whose email
equals the provider's email, ignoring case, but only when the provider marks
that email verified. If more than one login has that email, or the email isn't
verified, sign-in SHALL be refused and nothing SHALL be linked.

#### Scenario: Matching an existing login
- **WHEN** an unlinked person signs in at the provider with verified email
  "An.Peeters@example.org" and one login has email "an.peeters@example.org"
- **THEN** that login is linked to their subject and they are signed in to it,
  keeping its password

#### Scenario: Email not verified
- **WHEN** an unlinked person signs in with an email the provider doesn't mark
  verified
- **THEN** no login is linked or created, and the sign-in page says "Couldn't
  sign you in with Authentik. Ask the person who runs Reconciled."

#### Scenario: Two logins with the same email
- **WHEN** an unlinked person signs in with a verified email that two logins have
- **THEN** no login is linked, and the sign-in page says "Couldn't sign you in
  with Authentik. Ask the person who runs Reconciled."

### Requirement: An unknown identity creates a login
A sign-in whose subject isn't linked and whose verified email no login has SHALL
create a new login with that email, the provider's name, and no password, linked
to the subject. Who may reach this point SHALL be decided at the provider.

#### Scenario: First sign-in of a new person
- **WHEN** a person unknown to Reconciled signs in at the provider with a
  verified email
- **THEN** a login is created for them with no household, and the sign-in page
  says "This login isn't part of a household yet. Ask the person who runs
  Reconciled to add you."

#### Scenario: Joining through an invite
- **WHEN** that person opens a valid invite link, chooses "Join with Authentik"
  and signs in at the provider
- **THEN** they join that household and are signed in to it

#### Scenario: The invite stopped working meanwhile
- **WHEN** a person chooses "Join with Authentik" and the invite is used,
  revoked or expires before they return from the provider
- **THEN** they join nothing, and the invite page says "This invite link no
  longer works. Ask for a new one."

### Requirement: The provider's name stays current
On every sign-in through the provider the login's display name SHALL be updated
to the name the provider returns, when it returns one.

#### Scenario: Renamed at the provider
- **WHEN** a linked person's name changes in Authentik and they sign in again
- **THEN** the Household section shows the new name

### Requirement: The operator can unlink an identity
The operator SHALL see which logins are linked to a provider identity in Django
admin and SHALL be able to remove a link there. After that, the next sign-in
through the provider SHALL be matched again as an unlinked identity.

#### Scenario: Removing a link
- **WHEN** the operator removes a login's provider link in Django admin
- **THEN** the login still exists, and the next sign-in at the provider matches
  it again by verified email
