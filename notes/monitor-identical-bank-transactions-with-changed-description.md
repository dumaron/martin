# Monitor identical bank transactions whose description changed

Future feature, mentioned in the comment above `BankFileImport.exclude_already_imported`. Written on 2026-12-11,
while working on `identical-bank-transactions-in-one-import`.

## Background

Since the unique constraint on bank transactions is gone, an export can create several identical rows: same
description, booking date and amount, in the same bank account (e.g. two bus tickets bought the same day). A later
export skips them all as soon as one of them is already in the DB (see the comment on `exclude_already_imported`).

Separately, banks sometimes change the description of a transaction between two exports. The new description
makes the row look new, so it is imported again, and the pairing page shows the old one among its potential
duplicates (`BankTransaction.get_potential_duplicates`: same amount and date, any description, paired or not).
Marking it as a duplicate sets `duplicate_of` and takes it out of the pairing queue.

## The case to watch

The two things together: identical rows of a day get their description changed by a later export.

- Every new row is imported again, as none of them matches the old description.
- Every new row lists all the old identical rows *and* its new identical siblings as potential duplicates, with
  nothing telling which is which.
- Linking twins "in any order, one each" is fine, as they are interchangeable, but nothing stops linking two new
  rows to the same old one: `get_potential_duplicates` does not exclude old rows already used as `duplicate_of`
  target.

I don't expect it to happen often, so the idea is not to handle it but to notice it when it does.

## What a monitor could flag

- Groups of identical rows (same bank account, description, booking date and amount, more than one row) that have
  other rows with the same bank account, booking date and amount but a different description: the ambiguous
  duplicate case above.
- Transactions that are the `duplicate_of` target of more than one transaction: twins linked to the same original.

A broader check could catch these and other import problems at once: every `BankFileImport` stores the account
balance at export time, so the balance change between two exports of the same account should equal the sum of the
transactions booked in between. A mismatch means rows were lost or duplicated.

## To figure out

- Where the monitor shows up: its own page, a warning on the pairing page or on the import detail page, a
  Telegram message after an import. Martin has no monitoring concept yet.
- Whether the balance check is reliable for both banks: which dates the export balance refers to, and whether the
  exports include rows not yet booked.
