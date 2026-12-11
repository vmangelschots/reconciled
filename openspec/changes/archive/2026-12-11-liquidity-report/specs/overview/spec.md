# Spec Delta

## ADDED Requirements

### Requirement: Free money falling needs attention
Needs attention SHALL list free money when it was lower at the end of each
of the last three finished months than at the month end before, saying
"Free money down €N in 3 months" with the fall over those months. It SHALL
come after a lasting shortfall and open Reports on the Liquidity view. It
needs four month ends from the start month on.

#### Scenario: Three falls in a row
- **WHEN** on 10 May free money was 16,000.00 at the end of January,
  15,600.00 at the end of February, 15,100.00 at the end of March and
  14,500.00 at the end of April
- **THEN** Needs attention lists "Free money down €1,500 in 3 months",
  linking to Reports' Liquidity view

#### Scenario: One month up
- **WHEN** free money rose at the end of March but fell at the end of
  February and April
- **THEN** it is not listed

#### Scenario: Too early
- **WHEN** envelopes started in March and it is 10 May
- **THEN** it is not listed
