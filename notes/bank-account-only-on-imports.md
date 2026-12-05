# Bank account only on imports

Possible refactor, discussed on 2026-12-05 while linking `BankFileImport` to `BankAccount`. Not done there.

## The problem

The bank account is now stored twice: `BankFileImport.bank_account` and `BankTransaction.bank_account`.
`BankTransaction.file_import` is not nullable, so every transaction already reaches its account through its import:
the second foreign key is a denormalised copy, and nothing keeps the two in sync.

## Why the account belongs to the import

- A bank export is the statement of one account: every Fineco, Credem and Unicredit export so far covers a single
  account, and the data confirms it (no import has transactions on more than one account).
- `BankFileImport.export_date` and `BankFileImport.balance` only make sense for one account: a balance is always the
  balance of an account.
- Listing the imports of an account is a natural question (when was Credem last exported, with which balance), and it
  is the base for reconciling the export balance with YNAB.

Keeping imports generic and linking only transactions would make sense only for exports covering several accounts,
which none of my banks produces. Such a format could be handled as the exception, if it ever shows up.

## The idea

Drop `BankTransaction.bank_account` and keep the ergonomics with a property:

```python
@property
def bank_account(self):
	return self.file_import.bank_account
```

## Decisions to take when doing it

- **Queries**: `bank_account__personal=False` becomes `file_import__bank_account__personal=False` in the monthly
  report (`monthly_report.py`, `report_renderer.py`) and in `pair_transactions.py`; `YnabAccount` lookup in
  `create_ynab_transaction_from_bank_transaction.py` reads the property.
- **N+1 queries**: pages rendering the account of each transaction (pair transactions, potential duplicate warning,
  bank transaction list and detail) need `select_related('file_import__bank_account')`.
- **`bank_transaction_list.py`**: the `bank_account` column of the django-tables2 table must point at
  `file_import__bank_account` (an accessor), as a property cannot be ordered by.
- **Tests**: most test setups pass `bank_account=` to `BankTransaction.objects.create`; they would drop it and pass it
  to the import instead.
- **Timing**: best done together with the upload form asking for the account, which also removes
  `BANK_ACCOUNT_ID_BY_FILE_TYPE` from `bank_export_import.py`.
