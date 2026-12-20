# Spec Delta

## MODIFIED Requirements

### Requirement: The demo environment has no real integrations

The demo environment SHALL run without Enable Banking credentials, without an
OpenAI key, without a single sign-on provider and without a scheduled bank sync,
and SHALL NOT call those services. Its login SHALL be documented publicly, and
the environment SHALL be described as disposable.

#### Scenario: Everything works without credentials
- **WHEN** the demo environment runs with no Enable Banking or OpenAI values
- **THEN** the seeded household can be viewed, budgets can be edited and files
  can be imported, with only history-based behaviour for categories

#### Scenario: No sync is scheduled
- **WHEN** the demo environment's jobs are listed
- **THEN** no bank-sync job exists, and the app does not claim a next sync time

#### Scenario: Password sign-in only
- **WHEN** someone opens the demo's sign-in page
- **THEN** it offers only the username and password form, and the documented
  demo credentials sign in
