# data-backup Specification

## Purpose

Lets the user download their whole budget as one backup file from the app,
and later put the app back exactly as that file describes, without server
access.

## Requirements

### Requirement: Download a backup
The Settings page SHALL offer a Download backup button that downloads one
JSON file named `reconciled-backup-YYYY-MM-DD.json` after the day it was
made, holding the signed-in user's household only. The file SHALL record when it
was made, its backup format version, the app's database version, the household's
name, and how many accounts and transactions it holds. Only a signed-in user
SHALL be able to download one.

#### Scenario: Download a backup
- **WHEN** the user presses Download backup on 25 October 2026
- **THEN** the browser saves `reconciled-backup-2026-10-25.json`, and a
  success notification confirms it

#### Scenario: Not signed in
- **WHEN** a request for a backup comes without a signed-in session
- **THEN** it is refused and no data is returned

#### Scenario: Only this household
- **WHEN** a member of one household downloads a backup while another household
  has data
- **THEN** the file holds nothing from the other household

### Requirement: What a backup holds
A backup SHALL hold every account; every transaction, with its splits,
transfer links, value adjustments, notes and category guesses; categories
and tabs, with each pot's rule, which categories are Income and which
parents cover their subcategories; monthly rule amounts with the months their defaults apply from and
Save up to maximums; every pot's fills per month; yearly budgets;
bills with the months they count in; the budget settings; year plans with
their drafts, budgets, bills, income lines and applied records; expected items; loan setups and their
balance corrections, with the links
between scheduled adjustments and their installments, corrections and
payments; the remembered import mappings; when each account was last
imported into; and bank account links with their seen bank lines. Rows SHALL keep
their created and updated times and every link between them, but restored rows
SHALL get new ids.

#### Scenario: A transfer and a split survive a round trip
- **WHEN** the data holds a transfer from Crelan to Revolut and a
  supermarket line split into Groceries and Household, and the user
  downloads a backup and restores it
- **THEN** the two transfer sides are still linked to each other, and the
  split still has its two parts with their categories

#### Scenario: Last-import dates survive
- **WHEN** Crelan was last imported into on 20 October and a backup made
  after that is restored
- **THEN** the Overview still shows Crelan as last imported on 20 October

#### Scenario: An AI guess stays a guess
- **WHEN** a transaction has an unconfirmed AI category with its reason, and
  a backup of it is restored
- **THEN** the transaction is still waiting in Review with the same guess
  and reason

#### Scenario: A loan schedule survives
- **WHEN** "Mortgage" has a loan setup and a scheduled adjustment matched
  to a payment in Crelan, and a backup of it is restored
- **THEN** the setup has the same terms, the adjustment is still that
  installment's and linked to the same payment, and no adjustment is
  posted twice

#### Scenario: A correction survives
- **WHEN** "Mortgage" has a balance correction with a chosen payment, and
  a backup of it is restored
- **THEN** the correction has the same date, amount and payment, its
  adjustment is still linked to it, and the schedule is the same as
  before

#### Scenario: A deleted line stays deleted after a restore
- **WHEN** a synced line was deleted before a backup was made, and that
  backup is restored and the bank reports the line again
- **THEN** it is not created again

#### Scenario: Remembered account mappings survive
- **WHEN** an import mapping sends a Revolut product to "Revolut Pockets", and a
  backup of it is restored
- **THEN** the mapping still points at the restored "Revolut Pockets"

#### Scenario: Bills survive
- **WHEN** "Streaming" is a Bills category with Netflix 17.99 on the 5th,
  and a backup of it is restored
- **THEN** "Streaming" is still a Bills category with Netflix 17.99 on the
  5th, counting from the same month

#### Scenario: A backup from before bills
- **WHEN** a backup made before bills existed is restored
- **THEN** it restores, with no bills

#### Scenario: Bill history survives
- **WHEN** Netflix was 17.99 until October and is 19.99 from November, and
  a backup of it is restored
- **THEN** October still expects 17.99 and November 19.99

#### Scenario: Expected items survive
- **WHEN** "Salary" is expected in, 4,500.00 on the 25th, recognised by
  "Salary", and a backup of it is restored
- **THEN** "Salary" is still expected the same way

#### Scenario: A backup with recurring transactions
- **WHEN** a backup made before expected items holds a monthly recurring
  "Salary" of +4,500.00 starting 25 March in category "Salary", a weekly
  one, and a monthly one without a category
- **THEN** it restores with "Salary" as an expected item in, 4,500.00 on
  the 25th, recognised by "Salary", and without the other two

#### Scenario: Year plans survive
- **WHEN** 2027 has draft "Lean" with "Groceries" at 600.00 and a "Salary"
  income line, and "Fix" was applied on 12 June from July, and a backup of
  it is restored
- **THEN** "Lean" is still a draft with the same budgets and income, and
  "Fix" is still listed as applied on 12 June from July

#### Scenario: Default history survives
- **WHEN** "Groceries" is 650.00 until June and 550.00 from July, and a
  backup of it is restored
- **THEN** June still uses 650.00 and July 550.00

#### Scenario: A backup from before year plans
- **WHEN** a backup made before year plans existed is restored
- **THEN** it restores, with no drafts, and each monthly default applies to
  every month as before

#### Scenario: Fills survive
- **WHEN** "Groceries" tops up to 800.00 and was filled 800.00 in January
  and 612.00 in February, and a backup of it is restored
- **THEN** "Groceries" still tops up to 800.00 and January and February
  have the same fills

#### Scenario: A backup from before envelopes
- **WHEN** a backup made before envelopes, with "Groceries" at a 400.00
  monthly limit, is restored
- **THEN** it restores with "Groceries" topping up to 400.00, no fills and
  no start month, so the Budgets page asks to switch over

#### Scenario: Categories without a budget in an old backup
- **WHEN** a backup made before envelopes has "Gifts" without a limit and
  "Food" with a limit over its subcategories
- **THEN** "Gifts" restores as a pot without a rule and "Food" covers its
  subcategories

#### Scenario: Income and covering survive
- **WHEN** "Salary" is Income, "Food" covers its subcategories and "Home"
  groups them, and a backup is restored
- **THEN** "Salary" is still Income, "Food" still covers and "Home" still
  groups

### Requirement: What a backup leaves out
A backup SHALL NOT hold login users or their passwords. It SHALL NOT hold
imports that were never committed, the content of any uploaded bank file,
bank sessions, Enable Banking credentials or the household's AI choice. A restore
SHALL leave the household's credentials and AI choice as they are.

#### Scenario: No users in the file
- **WHEN** the user downloads a backup
- **THEN** the file contains no usernames or password hashes

#### Scenario: An unfinished import is left out
- **WHEN** a CSV was uploaded but its import was never committed, and the
  user downloads a backup
- **THEN** the backup has neither that import nor the file's lines

#### Scenario: Reconnect after a restore
- **WHEN** a backup with a link from "Crelan" to a bank account is restored
- **THEN** the link is kept, shows as needing to reconnect, and reconnecting
  that bank resumes it, so no bank access came from the file

#### Scenario: Credentials and AI choice stay
- **WHEN** a household with Enable Banking credentials and AI turned off restores
  a backup
- **THEN** the credentials still work and AI stays off

### Requirement: Check a backup before restoring
After the user picks a file to restore, the Settings page SHALL show what
the file holds before anything changes: when it was made and how many
accounts and transactions it has, plus the household's name if it came from
another household. It SHALL warn that restoring replaces everything in this
household for all its members. Nothing SHALL change until the user confirms.
Cancelling SHALL leave the data as it was.

#### Scenario: Confirm shows what the file holds
- **WHEN** the user picks a backup made on 20 October 2026 with 3 accounts
  and 1,204 transactions
- **THEN** a confirmation shows "Made 20 Oct 2026 · 3 accounts · 1,204
  transactions" and warns that everything in this household is replaced for all
  its members, and that other households aren't touched

#### Scenario: A backup from another household
- **WHEN** the user picks a backup made by "The Peeters household" from a
  different household
- **THEN** the confirmation shows "Made 20 Oct 2026 · The Peeters household · 3
  accounts · 1,204 transactions"

#### Scenario: Not a backup
- **WHEN** the user picks a file that isn't a Reconciled backup, such as a
  bank CSV
- **THEN** an error says the file isn't a Reconciled backup, and no
  confirmation is offered

#### Scenario: Cancel
- **WHEN** the user cancels the confirmation
- **THEN** nothing in the app changes

### Requirement: Restore replaces everything
A confirmed restore SHALL delete all of the household's data that a backup holds,
plus its unfinished imports, and put back exactly the backup's data in that
household. It SHALL NOT change another household's data, whatever the file holds.
Rows created after the restore SHALL NOT clash with restored ids. The signed-in
user SHALL stay signed in. Afterwards the app SHALL show the restored data
and confirm with the number of accounts and transactions restored.

#### Scenario: Restore an older backup
- **WHEN** the household holds 1,250 transactions and the user restores a backup
  holding 1,204
- **THEN** the household holds exactly the backup's 1,204 transactions, and a
  notification says "Restored 3 accounts and 1,204 transactions. Reconnect your
  banks in Settings."

#### Scenario: Adding data after a restore
- **WHEN** the user adds a transaction right after a restore
- **THEN** it is saved normally, with no id clash

#### Scenario: Still signed in
- **WHEN** a restore finishes
- **THEN** the user is still signed in and lands on the restored data
  without having to sign in again

#### Scenario: Other households are untouched
- **WHEN** one household restores a backup while another household has data
- **THEN** the other household's data is exactly as it was

#### Scenario: A restore during a sync
- **WHEN** a member restores a backup while their household's sync is running
- **THEN** the restore is refused with a message and nothing changes

#### Scenario: Restoring from a stale tab
- **WHEN** a user restores a backup in a tab showing a household that's no longer
  the active one
- **THEN** the restore is refused and neither household changes

#### Scenario: A remembered account no longer exists
- **WHEN** the selected account in the browser was removed by a restore
- **THEN** the app falls back to its default account view

### Requirement: A restore is all or nothing
The system SHALL check the whole file before changing anything. If the file
is damaged, incomplete or holds data that can't be saved, or if any step of
the restore fails, the system SHALL leave the app's data exactly as it was
and report the reason. A row pointing at anything outside the file SHALL count as
data that can't be saved.

#### Scenario: A damaged file
- **WHEN** the user restores a backup whose JSON was cut off halfway
- **THEN** an error says the backup can't be read, and every account and
  transaction is still there as before

#### Scenario: A row that can't be saved
- **WHEN** a backup holds a transaction pointing at an account that isn't in
  the file
- **THEN** the restore fails with an error, and the app's data is unchanged

#### Scenario: A file aimed at another household
- **WHEN** an edited backup holds a row pointing at an id of another household's
  account
- **THEN** the restore fails with an error, and neither household changes

### Requirement: Backups across app versions
A backup made by this version of the app or an older one SHALL restore into the
user's household, with any data added since then taking its default. A backup made
by a newer version, or with a backup format version this app doesn't know, SHALL be
refused before anything changes, with a message to update the app first.

#### Scenario: Backup from an older version
- **WHEN** a backup made before a later version added a new transaction
  field is restored
- **THEN** it restores, and the new field holds its default for every
  restored transaction

#### Scenario: Backup from before households
- **WHEN** a backup made before households existed is restored
- **THEN** it restores into the user's household

#### Scenario: Backup from a newer version
- **WHEN** the user restores a backup made by a newer version of the app
- **THEN** it is refused with "This backup was made by a newer version of
  Reconciled. Update the app, then restore it.", and nothing changes

### Requirement: Buffers and saving survive a backup
A backup SHALL hold which pots are buffers and which categories count as
saving. A backup made before reserves SHALL restore with no buffers and no
category counting as saving. A backup from before buffers replaced reserves
SHALL restore its reserves as buffers when their rule has a maximum, and
without goals or linked accounts.

#### Scenario: The buffer survives
- **WHEN** "Emergency budget" is a buffer, "Pension" counts as saving, and a
  backup is restored
- **THEN** "Emergency budget" is still a buffer and "Pension" still counts as
  saving

#### Scenario: A backup from before reserves
- **WHEN** a backup made before reserves is restored
- **THEN** it restores with no buffers and no category counting as saving

#### Scenario: A backup with reserves and a linked bond
- **WHEN** a backup holds "Buffer", a reserve that saves up to 10,000.00 with
  a 20,000.00 goal linked to "Bond 2027", and "Gifts", a reserve without a
  rule
- **THEN** "Buffer" restores as a buffer with a goal of 10,000.00, "Bond
  2027" restores as an ordinary account, and "Gifts" restores as an ordinary
  pot

### Requirement: Conditions survive a backup
A backup SHALL hold each rule's condition with its buffer and percentage. A
backup made before conditions SHALL restore without any.

#### Scenario: The halving rule survives
- **WHEN** "Spending money" is halved while Emergency budget is below its
  goal and a backup is restored
- **THEN** "Spending money" still has the condition on the restored
  Emergency budget at 50%

#### Scenario: A backup from before conditions
- **WHEN** a backup made before conditions is restored
- **THEN** it restores with no conditions
