# Spec Delta

## ADDED Requirements

### Requirement: The saving share of money out
For each report month the system SHALL report how much of money out went
into saving: money out in categories marked "Counts as saving", and the
principal part of matched installments paid from loans' payment
categories. A split counts through its parts.

#### Scenario: Pension and the mortgage
- **WHEN** in March money out is 3,100.00, including 150.00 in "Pension"
  (counts as saving) and a 944.22 mortgage payment whose installment had
  450.97 principal
- **THEN** March reports 600.97 of money out into saving

#### Scenario: Interest isn't saving
- **WHEN** the same installment had 493.25 interest
- **THEN** that 493.25 is not counted as saving

#### Scenario: An unmatched payment
- **WHEN** a mortgage payment isn't matched to an installment
- **THEN** none of it counts as saving until it is matched

### Requirement: Saving in In vs out
When any month of the period has money out into saving, In vs out SHALL
show that part of each money-out bar in a lighter shade, labelled "into
saving" in its legend. The tooltip and the table SHALL show the month's
saving next to its money out.

#### Scenario: Hovering March
- **WHEN** the user hovers March, with 3,100.00 out of which 600.97 into
  saving
- **THEN** the tooltip shows money out €3,100 "of which €601 into saving"

#### Scenario: No saving marked
- **WHEN** no category counts as saving and no loan installment was matched
  in the period
- **THEN** In vs out shows as before, without the saving shade
