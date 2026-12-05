# Bank export formats as strategies

Possible refactor, discussed on 2026-12-05 while working on `bank-import-export-metadata`. Not done there.

## The problem

Every per-bank decision about an export is made by checking `BankFileImport.file_type`, and the check is
repeated in several places:

- the `BankFileImport.bank` property
- `BankFileImport.get_file_rows`, plus the Fineco-only `_find_fineco_header_row`
- `BankFileImport._read_fineco_export_summary` / `_read_credem_export_summary`
- the two lookup dicts in `BankFileImport.save()`, one of which points at
  `BankTransaction.from_fineco_bank_account_xslx_row` / `from_credem_csv_row`
- `FILE_TYPE_BY_EXTENSION` in `apps/website/pages/bank_export_import/bank_export_import.py`

So each bank's format is spread across two models and the upload page, all keyed by an enum.

## The idea

One object per bank format, behind a shared `Protocol`, holding everything about that format:

```python
# core/bank_exports/bank_export.py
class BankExport(Protocol):
	bank_name: str

	def read_summary(self, bank_file) -> ExportSummary: ...
	def read_rows(self, bank_file) -> list[Row]: ...
	def to_bank_transaction(self, row: Row, file_import) -> BankTransaction: ...

# core/bank_exports/fineco_xlsx_export.py, core/bank_exports/credem_csv_export.py
class FinecoXlsxExport: ...
class CredemCsvExport: ...

# BankFileImport
BANK_EXPORTS = {
	FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT: FinecoXlsxExport(),
	FileType.CREDEM_CSV_EXPORT: CredemCsvExport(),
}

@property
def bank_export(self) -> BankExport:
	return BANK_EXPORTS[self.file_type]
```

`BankFileImport` keeps only the generic work: save the file, ask its export for the summary and the rows, and
bulk-create the transactions. Adding a bank becomes adding one class.

## Decisions to take when doing it

- **`Protocol` rather than an abstract base class**: it fits the typed style, and the two classes share no code
  to inherit. Named after what it represents (`BankExport`) rather than `Strategy`.
- **Move the row-to-transaction functions out of `BankTransaction`**: they are format knowledge. Their tests
  (`BankTransactionFromFinecoXslxRowTest`, `BankFileImportFinecoHeaderDetectionTest`) would move too, and get
  simpler: they could pass rows straight in, without creating a `BankFileImport` and patching `get_file_rows`.
- **Unicredit file types**: `UNICREDIT_BANK_ACCOUNT_CSV_EXPORT` and `UNICREDIT_DEBIT_CARD_CSV_EXPORT` are still in
  the enum but cannot be parsed today (`save()` would call a missing parsing function). With the map, such an
  import would fail on a missing key instead. Removing them from the enum needs checking whether old imports in
  the database still use them.
- **File extensions** (optional): each class could declare its extension, so the upload page builds
  `FILE_TYPE_BY_EXTENSION` from the same map, removing the last separate list of banks.

Best done as its own refactor, not mixed with a feature change.
