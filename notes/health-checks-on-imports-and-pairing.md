# Health checks on bank imports and pairing

Future feature. Written on 2026-12-15, while working on the account balance trend page
(`account-balance-trend`). Related: `monitor-identical-bank-transactions-with-changed-description.md`, whose "broader
check" is the first one below.

## Why

In theory bank data should never be inconsistent: an export carries every movement of its window and the balance of
its last day. In practice it has been: identical transactions (same description, booking date and amount) used to be
collapsed into one by the import, and nothing told me. I found out by chance.

That bug is fixed, and exports now store their balance, so from now on a mismatch can be noticed. If numbers don't
add up, the likely cause is something wrong in the import or in the pairing, and I want to know right away rather than
from an odd chart months later.

`reconstruct_daily_balances` doesn't warn about it: when exports and movements disagree it trusts the exports, and the
difference shows up as a jump on the day after the earlier export. It only raises an error on a movement booked after
the last known balance.

## Checks on the imports

- **Balance between two exports:** for two consecutive exports of the same account, the balance change must equal the
  sum of the movements booked after the first export day, up to the second export day included, leaving out the ones
  with `duplicate_of` set. The sign of the difference doesn't say by itself whether rows were lost or duplicated, but
  its amount is a good hint of which transaction to look for.
- **Movements after the last balance:** the case that makes `reconstruct_daily_balances` fail. It is better to be
  warned at import time than to find the page broken.
- **Export without a balance or a date:** the bank probably changed its format.

On 2026-12-15 Fineco and Credem have one export with a balance each, so the first check has nothing to compare until
the next import. Older imports have no balance and can't be checked.

## Checks on the pairing

- A bank transaction paired with a YNAB transaction of a different amount.
- A YNAB transaction paired with more than one bank transaction.
- A bank transaction paired with a YNAB transaction deleted, or no longer cleared, in YNAB.
- A bank transaction both paired and marked as a duplicate.

Some of these can be legitimate, so they are things to look at, not errors.

## To figure out

- Where the warnings show up: the import page right after an upload, a page of their own, a Telegram message.
- When the checks run: after each import and YNAB sync, or on a schedule.
- How to mark a mismatch as known, so it doesn't warn forever.
- An export made in the middle of the day: movements booked later that day are missing from its balance, and would look
  like a mismatch with the next export.
