# Spec Delta

## MODIFIED Requirements

### Requirement: Create a token
A signed-in user SHALL be able to create a personal access token in a "MCP
access" section of Settings. They give it a name and choose its access:
"Read only" (the default) or "Read & write". The token belongs to that user
and to their active household. Before creating it, the section SHALL say
that an assistant with the token can read all of the household's data and
passes what it reads on to its model provider, and that with "Read & write"
it can also add, categorize and split transactions.

#### Scenario: Creating a token
- **WHEN** a user in "The Peeters household" creates a token named "Laptop
  Claude Code"
- **THEN** the token is created for that user and that household, read
  only, and it appears in the section's list

#### Scenario: Creating a read & write token
- **WHEN** a user creates a token named "Budget helper" and chooses "Read &
  write"
- **THEN** the token is created with read & write access, and an MCP client
  using it can add, categorize and split transactions

#### Scenario: A name is required
- **WHEN** a user tries to create a token with an empty name
- **THEN** the token isn't created and the name field says a name is needed

### Requirement: List my tokens
The section SHALL list the user's own tokens for the active household: name,
access ("Read only" or "Read & write"), first characters, when it was
created and when it was last used ("Never used" before its first use).
Tokens of other members SHALL NOT be listed, and neither SHALL tokens for
the user's other households.

#### Scenario: Two members
- **WHEN** two members of a household each created a token
- **THEN** each of them sees only their own token in the list

#### Scenario: Two households
- **WHEN** a user has a token for each of their two households
- **THEN** the list shows the token of whichever household is active

#### Scenario: Last used
- **WHEN** a token was used by an MCP client five minutes ago
- **THEN** its row says it was last used about five minutes ago

#### Scenario: Access is shown
- **WHEN** a user has a read-only token and a read & write token
- **THEN** each row shows its token's access, with read & write marked so
  it stands out

## ADDED Requirements

### Requirement: Access is fixed once created
A token's access SHALL NOT change after it is created. Tokens created before
access could be chosen SHALL be read only. To give an assistant different
access, the user creates a new token and revokes the old one.

#### Scenario: A token from before write access existed
- **WHEN** a user had a token before tokens could write
- **THEN** it is listed as "Read only" and its client can't call the write
  tools

#### Scenario: No way to upgrade
- **WHEN** a user looks at a read-only token's row
- **THEN** the row offers no way to change its access, only to revoke it
