# Bank file import creates transactions in `save()`

Open problem, found on 2026-12-11 while working on `identical-bank-transactions-in-one-import`. Not addressed there.

## The problem

`BankFileImport.save()` does much more than saving: it reads the export summary (export date and balance), reads
every row, and creates the bank transactions not already imported. It runs on *every* save, not only on creation.

- Any later save re-runs the whole import: an edit from the admin (where `BankFileImport` is registered), or a
  `save()` after changing a field. `exclude_already_imported` makes it add no row, but the file is read again, and
  the save fails if the file is not in `media/` (e.g. the dev DB, whose files live on the Pi).
- Tests work around the side effect to get a plain import row: 4 places use `BankFileImport.objects.bulk_create(...)`
  to skip `save()`, and 2 test classes patch `read_rows` to return nothing.

What I actually want: transactions are created only when the import is created.

## Option 1: guard in `save()`

```python
@db_transaction.atomic
def save(self, *args, **kwargs):
	creating = self._state.adding
	super().save(*args, **kwargs)
	if not creating:
		return
	...
```

- Smallest change.
- `save()` still does more than saving, and tests still need their workarounds to get a plain import row.

## Option 2: a mutation (preferred)

Move the import into `core/mutations/import_bank_export.py`, like `sync_ynab_transactions` and friends:

```python
@db_transaction.atomic
def import_bank_export(bank_file, file_type, bank_account) -> BankFileImport:
	# creates the BankFileImport (with export_date and balance from read_summary),
	# then bulk_creates the transactions not already imported
```

- `BankFileImport` goes back to a plain model; `exclude_already_imported` can stay on it, as it only reads.
- `BankFileImportForm.persist` calls the mutation.
- "Only on creation" comes from the design instead of a check: the mutation is the only way to create transactions.
- Tests wanting a plain import row can use `BankFileImport.objects.create(...)` again (drop the `bulk_create` and
  `read_rows` patching workarounds); tests exercising the import (`bank_file_import_integration_test.py`) call the
  mutation.
- The `@db_transaction.atomic` currently on `save()` moves to the mutation.

To figure out:

- the admin "Add" form would create an import with no transactions: make `BankFileImport` read-only in the admin,
  or leave it as is since imports only come from the upload page.
