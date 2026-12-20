# Spec Delta

## MODIFIED Requirements

### Requirement: Accept an invite
The invite page SHALL name the household and warn that members see all its data.
A person SHALL be able to create a login there, or sign in with an existing one,
and join. When single sign-on is configured, they SHALL also be able to join by
signing in through the provider. Joining SHALL make that household active. Only a
valid link SHALL reveal the household's name.

#### Scenario: A new person accepts
- **WHEN** someone opens a valid invite, and chooses a username and password
- **THEN** their login is created, they join the household, and they are signed in

#### Scenario: An existing user accepts
- **WHEN** a signed-in user opens a valid invite and confirms
- **THEN** they join that household too, keeping their other households

#### Scenario: Joining through the provider
- **WHEN** someone opens a valid invite on an instance with Authentik configured,
  chooses "Join with Authentik" and signs in at the provider
- **THEN** the login their provider identity resolves to joins the household,
  keeping any other households, and they are signed in to it

#### Scenario: No provider configured
- **WHEN** someone opens a valid invite on an instance without single sign-on
- **THEN** the page offers only the username and password choices

#### Scenario: Already a member
- **WHEN** a member of the household opens an invite to it
- **THEN** a message says they're already a member, and the link can still be used

#### Scenario: A used, expired or revoked link
- **WHEN** someone opens a link that was used, has expired, was revoked or never
  existed
- **THEN** the page says "This invite link no longer works. Ask for a new one.",
  with nothing about any household

#### Scenario: A username that's taken
- **WHEN** someone chooses a username already in use
- **THEN** an error says so, and the invite stays unused

### Requirement: The operator manages households and logins
A login SHALL only be created through an invite, by the operator, or by a first
sign-in through a configured single sign-on provider. The operator SHALL create
households outside the app's pages, in Django admin or with a command, getting an
invite link for the first member, and SHALL be able to remove members and delete
a household with all of its data. Django admin SHALL NOT show budget data or
credentials.

#### Scenario: A new household
- **WHEN** the operator creates a household
- **THEN** they get an invite link, and whoever accepts it is in an empty household

#### Scenario: No open sign-up
- **WHEN** someone without an invite and without access at a configured provider
  tries to create a login
- **THEN** there is no way to do so

#### Scenario: Created through the provider
- **WHEN** someone with access at the provider signs in for the first time
  without an invite
- **THEN** a login is created for them, but it reaches no budget data until it
  joins a household

#### Scenario: Deleting a household
- **WHEN** the operator deletes a household
- **THEN** all its data and memberships are gone and other households are unchanged

### Requirement: The sign-in page explains how to get a login
The sign-in page SHALL say that a login comes from an invite link, and who to ask
for one. It SHALL NOT offer any form or link for creating a login; a configured
single sign-on provider's button SHALL be the only other way in.

#### Scenario: Someone without a login
- **WHEN** someone opens the sign-in page
- **THEN** they read "New here? Ask someone in your household, or whoever runs
  Reconciled, for an invite link."
- **AND** the page has no form or link for creating a login

### Requirement: Household section in Settings
Settings SHALL show a Household section first, with the household's name, its
members with the signed-in user marked, pending invites, and Leave household when
allowed. A member SHALL be shown by their display name when they have one, and
by their username otherwise. The name SHALL NOT be editable here, and members
SHALL NOT be able to remove each other.

#### Scenario: Viewing the household
- **WHEN** a member opens Settings
- **THEN** the Household section shows the name and all members, with "You" next
  to their own login, and nothing from any other household, even one the user
  also belongs to

#### Scenario: A member created through the provider
- **WHEN** the household has a member whose login was created by signing in
  through Authentik with the name "An Peeters"
- **THEN** the Household section lists them as "An Peeters", not by an
  internal username

### Requirement: Change your own password
A signed-in user who has a password SHALL be able to change it in the Household
section by giving the current one, and SHALL stay signed in. A login without a
password SHALL NOT be offered Change password.

#### Scenario: Change password
- **WHEN** a user enters their current password and a new one
- **THEN** the password changes, they stay signed in, and a notification says
  "Password changed."

#### Scenario: Wrong current password
- **WHEN** a user enters the wrong current password
- **THEN** the password doesn't change and an error says so

#### Scenario: A login without a password
- **WHEN** a user whose login was created through the provider opens the
  Household section
- **THEN** Change password isn't offered
