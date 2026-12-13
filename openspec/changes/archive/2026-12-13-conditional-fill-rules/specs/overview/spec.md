# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: Free money falling needs attention`
- TO: `### Requirement: Buffer money falling needs attention`

## MODIFIED Requirements

### Requirement: Buffer money falling needs attention
Needs attention SHALL list buffer money when it was lower at the end of each
of the last three finished months than at the month end before, saying
"Buffer money down €N in 3 months" with the fall over those months. It SHALL
come after a lasting shortfall and open Reports on the Liquidity view. It
needs four month ends from the start month on.

#### Scenario: Three falls in a row
- **WHEN** on 10 May buffer money was 16,000.00 at the end of January,
  15,600.00 at the end of February, 15,100.00 at the end of March and
  14,500.00 at the end of April
- **THEN** Needs attention lists "Buffer money down €1,500 in 3 months",
  linking to Reports' Liquidity view

#### Scenario: One month up
- **WHEN** buffer money rose at the end of March but fell at the end of
  February and April
- **THEN** it is not listed

#### Scenario: Too early
- **WHEN** envelopes started in March and it is 10 May
- **THEN** it is not listed

## ADDED Requirements

### Requirement: A buffer making pots fill less needs attention
Needs attention SHALL list each buffer whose condition holds for pots this
month, with how far it is below its goal and those pots with their word
(halved, paused or N%), such as "Emergency budget €3,000 below goal ·
Spending money halved". It SHALL come after buffer money falling and open
the buffer's sheet on Budgets. A buffer below its goal that no pot depends on
SHALL NOT be listed.

#### Scenario: Spending money halved
- **WHEN** Emergency budget ended last month 3,000.00 below its goal and
  "Spending money" fills 50% while it is
- **THEN** Needs attention lists "Emergency budget €3,000 below goal ·
  Spending money halved", opening Emergency budget's sheet

#### Scenario: Two pots
- **WHEN** "Hobbies" also fills 0% while it is
- **THEN** the item reads "Emergency budget €3,000 below goal · Hobbies
  paused, Spending money halved"

#### Scenario: Nobody depends on it
- **WHEN** Emergency budget is below its goal and no pot has a condition on
  it
- **THEN** it is not listed
