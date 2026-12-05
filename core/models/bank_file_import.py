import csv
import datetime as dt
import re
from decimal import Decimal
from itertools import takewhile

import tablib
from django.db import models

from core.models.bank_transaction import BankTransaction, fix_italian_floating_point

type ExportSummary = tuple[dt.date | None, Decimal | None]  # (export date, account balance)


def parse_italian_date(string: str) -> dt.date:
	return dt.datetime.strptime(string, '%d/%m/%Y').date()


def parse_italian_amount(string: str) -> Decimal:
	return Decimal(fix_italian_floating_point(string))


class BankFileImport(models.Model):
	class FileType(models.TextChoices):
		UNICREDIT_BANK_ACCOUNT_CSV_EXPORT = 'UNICREDIT_BANK_ACCOUNT_CSV_EXPORT'
		FINECO_BANK_ACCOUNT_XLSX_EXPORT = 'FINECO_BANK_ACCOUNT_XLSX_EXPORT'
		UNICREDIT_DEBIT_CARD_CSV_EXPORT = 'UNICREDIT_DEBIT_CARD_CSV_EXPORT'
		CREDEM_CSV_EXPORT = 'CREDEM_CSV_EXPORT'

	id = models.AutoField(primary_key=True)
	file_type = models.CharField(max_length=255, choices=FileType)
	bank_file = models.FileField(upload_to='uploads/')

	# The day this file has been imported into Martin
	import_date = models.DateTimeField(auto_now_add=True)

	# The day this file has been exported from the bank. Ideally the same it has been imported here - at least in prod
	export_date = models.DateField(null=True, blank=True)

	# The balance of the bank account at the time of import
	balance = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

	class Meta:
		db_table = 'bank_file_imports'

	# Could the need for this "bank" property be a DB modeling smell? Maybe it makes more sense to link the import
	# to a bank account?
	@property
	def bank(self):
		if self.file_type == BankFileImport.FileType.CREDEM_CSV_EXPORT:
			return 'Credem'
		elif (
			self.file_type == BankFileImport.FileType.UNICREDIT_BANK_ACCOUNT_CSV_EXPORT
			or self.file_type == BankFileImport.FileType.UNICREDIT_DEBIT_CARD_CSV_EXPORT
		):
			return 'Unicredit'
		return 'Fineco'

	def __str__(self):
		return f'{self.import_date} - {self.file_type}'

	def _find_fineco_header_row(self):
		"""
		Dynamically find the row number where 'Data_Operazione' appears in the Fineco XLSX file.
		Returns the number of rows to skip before the header row.
		"""
		# Load the entire file without skipping any lines
		# Note: tablib automatically uses the first physical row as header (not shown in iteration)
		dataset = tablib.Dataset().load(self.bank_file, format='xlsx')

		# Check if Data_Operazione is already in the headers (first physical row)
		if dataset.headers and 'Data_Operazione' in dataset.headers:
			return 0  # No rows to skip, it's already the header

		# Search for the row containing 'Data_Operazione'
		# The index represents rows after the automatically-used header,
		# so we need to add 1 to get the correct skip_lines value
		for index, row in enumerate(dataset):
			if row and 'Data_Operazione' in row:
				return index + 1

		# If not found, return 0 (no rows to skip)
		return 0

	def get_file_rows(self):
		if self.file_type == BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT:
			# Fineco exports an XLSX file with a variable number of header rows
			# Dynamically find how many rows to skip by locating 'Data_Operazione'
			rows_to_skip = self._find_fineco_header_row()
			all_rows = tablib.Dataset().load(self.bank_file, format='xlsx', skip_lines=rows_to_skip).dict

			# Filter out rows where Data_Operazione is not a valid date
			# (Fineco uses "-" for authorized but not yet processed transactions)
			return list(filter(lambda row: row.get('Data_Operazione') != '-', all_rows))
		else:
			with open(self.bank_file.path, 'r') as text_mode_file:
				if self.file_type == BankFileImport.FileType.CREDEM_CSV_EXPORT:
					# Skip the first 7 lines for Credem files as they have a different format
					for _ in range(11):
						next(text_mode_file)
				f = csv.DictReader(text_mode_file, delimiter=';')
				return list(f)

	def _read_fineco_export_summary(self) -> ExportSummary:
		"""
		Read the export date and the account balance from the introduction rows of a Fineco XLSX export, e.g.
		`Periodo Dal: 31/08/2026 Al: 29/11/2026` and `Saldo Finale: 73.352,30`.
		The balance only accounts for the movements already booked.
		"""
		rows = tablib.Dataset().load(self.bank_file, format='xlsx', headers=False)
		introduction_rows = takewhile(lambda row: row[0] != 'Data_Operazione', rows)
		introduction = '\n'.join(map(lambda row: str(row[0]), introduction_rows))

		export_date_match = re.search(r'Periodo Dal: \S+ Al: (\d{2}/\d{2}/\d{4})', introduction)
		balance_match = re.search(r'Saldo Finale: (-?[\d.]+,\d{2})', introduction)

		return (
			parse_italian_date(export_date_match.group(1)) if export_date_match else None,
			parse_italian_amount(balance_match.group(1)) if balance_match else None,
		)

	def _read_credem_export_summary(self) -> ExportSummary:
		"""
		Read the export date and the account balance from the `key:;value` lines heading a Credem CSV export, e.g.
		`Saldo al:;22/11/2026` and `Saldo contabile:;2.763,15`.
		The booked balance is used rather than the available one (`Saldo disponibile`), which also subtracts the
		authorized but not yet booked movements.
		"""
		with open(self.bank_file.path, 'r') as text_mode_file:
			heading_lines = takewhile(lambda line: line.strip() != '', text_mode_file)
			heading = {key: value for key, value, *_ in csv.reader(heading_lines, delimiter=';')}

		export_date = heading.get('Saldo al:')
		# `Saldo contabile` rather than `Saldo disponibile`: it matches Fineco's `Saldo Finale`, which only counts
		# booked movements, so the balances of the two banks can be compared
		balance = heading.get('Saldo contabile:')

		return (
			parse_italian_date(export_date) if export_date else None,
			parse_italian_amount(balance) if balance else None,
		)

	def save(self, *args, **kwargs):
		imported = super().save(*args, **kwargs)

		summary_reading_strategy = {
			BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT: self._read_fineco_export_summary,
			BankFileImport.FileType.CREDEM_CSV_EXPORT: self._read_credem_export_summary,
		}.get(self.file_type)

		if summary_reading_strategy is not None:
			self.export_date, self.balance = summary_reading_strategy()
			super().save(update_fields=['export_date', 'balance'])

		strategy_mapping = {
			BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT: BankTransaction.from_fineco_bank_account_xslx_row,
			BankFileImport.FileType.CREDEM_CSV_EXPORT: BankTransaction.from_credem_csv_row,
		}

		file_parsing_strategy = strategy_mapping.get(self.file_type, None)

		# When saving, we want it to create many single transactions entries as per file (if a strategy is defined)
		rows = self.get_file_rows()
		bank_transactions = list(map(lambda row: file_parsing_strategy(row, self), rows))

		# Given that we have a unique constraint based on SQL based on description, date and amount, the already-imported
		# transactions will trigger an error. However, by using `ignore_conflicts`, we can just simulate a behavior where
		# the duplicates are just skipped
		BankTransaction.objects.bulk_create(bank_transactions, ignore_conflicts=True)
		return imported
