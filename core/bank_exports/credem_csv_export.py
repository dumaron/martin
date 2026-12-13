import csv
from datetime import datetime
from itertools import takewhile

from django.db.models.fields.files import FieldFile

from core.bank_exports.bank_export import (
	ExportSummary,
	Row,
	fix_italian_floating_point,
	parse_italian_amount,
	parse_italian_date,
)
from core.models.bank_transaction import BankTransaction, clean_description


class CredemCsvExport:
	bank_name = 'Credem'
	file_extension = '.csv'

	def read_summary(self, bank_file: FieldFile) -> ExportSummary:
		"""
		Read the export date and the account balance from the `key:;value` lines heading a Credem CSV export, e.g.
		`Saldo al:;22/11/2026` and `Saldo contabile:;2.763,15`.
		The booked balance is used rather than the available one (`Saldo disponibile`), which also subtracts the
		authorized but not yet booked movements.
		"""
		with open(bank_file.path, 'r') as text_mode_file:
			heading_lines = takewhile(lambda line: line.strip() != '', text_mode_file)
			heading = {key: value for key, value, *_ in csv.reader(heading_lines, delimiter=';')}

		export_date = heading.get('Saldo al:')
		balance = heading.get('Saldo contabile:')

		return {
			'export_date': parse_italian_date(export_date) if export_date else None,
			'balance': parse_italian_amount(balance) if balance else None,
		}

	def read_rows(self, bank_file: FieldFile) -> list[Row]:
		with open(bank_file.path, 'r') as text_mode_file:
			# Skip the first 7 lines for Credem files as they have a different format
			for _ in range(11):
				next(text_mode_file)
			return list(csv.DictReader(text_mode_file, delimiter=';'))

	def to_bank_transaction(self, row: Row, file_import) -> BankTransaction:
		description = clean_description(row['Descrizione:'])
		booking_date = datetime.strptime(row['Data contabile'], '%d/%m/%Y').date()

		return BankTransaction(
			description=description,
			amount=float(fix_italian_floating_point(row['Importo']) or 0),
			transaction_date=BankTransaction.find_transaction_date_in_description(description, booking_date),
			booking_date=booking_date,
			file_import=file_import,
		)
