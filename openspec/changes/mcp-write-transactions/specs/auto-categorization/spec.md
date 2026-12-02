# Spec Delta

## MODIFIED Requirements

### Requirement: Guessed categories are unconfirmed and record their source
A category the categorizer sets SHALL be marked unconfirmed, with its
source: "history" or "ai". A category an assistant sets through the MCP
endpoint without confirming it SHALL be marked unconfirmed with source "ai"
and the assistant's short reason, if it gave one. A category the user
assigns or confirms SHALL be confirmed.

#### Scenario: A guess is unconfirmed
- **WHEN** the categorizer sets "Groceries" on a transaction from history
- **THEN** the transaction's category is "Groceries", unconfirmed, with
  source "history"

#### Scenario: An AI guess is unconfirmed
- **WHEN** the categorizer sets "Eating out" on a transaction from an AI
  guess
- **THEN** the transaction's category is "Eating out", unconfirmed, with
  source "ai"

#### Scenario: An assistant's unconfirmed category
- **WHEN** an assistant sets "Eating out" on a transaction through the MCP
  endpoint without confirming it, giving the reason "Payee is a pizzeria"
- **THEN** the transaction's category is "Eating out", unconfirmed, with
  source "ai", and the Review page shows it as an AI guess with that reason

#### Scenario: An assistant's unconfirmed category on a split part
- **WHEN** an assistant splits a transaction and leaves a part's
  "Household" category unconfirmed
- **THEN** that part shows the AI guess style in the ledger and is listed
  on the Review page until the user confirms or corrects it
