import re
from itertools import takewhile

import tablib
from django.db.models.fields.files import FieldFile

from core.bank_exports.bank_export import ExportSummary, Row, parse_italian_amount, parse_italian_date
from core.models.bank_transaction import BankTransaction, clean_description

HEADER_FIRST_COLUMN_LABEL = 'Data_Operazione'


class FinecoXlsxExport:
	bank_name = 'Fineco'
	file_extension = '.xlsx'

	@staticmethod
	def find_header_row(bank_file: FieldFile) -> int:
		"""
		Fineco exports start with some "key: value" rows before transaction table. This function finds where that table
		starts (beginning with its header).
		"""
		# Note: tablib automatically uses the first physical row as header (not shown in iteration)
		dataset = tablib.Dataset().load(bank_file, format='xlsx')

		# Search for the row containing 'Data_Operazione', which is the first column of the header
		# The index represents rows after the automatically-used header, so we need to add 1
		for index, row in enumerate(dataset):
			if row and HEADER_FIRST_COLUMN_LABEL in row:
				return index + 1

		raise Exception('Malformed fineco file: no header found')

	def read_summary(self, bank_file: FieldFile) -> ExportSummary:
		"""
		Read the export date and the account balance from the introduction rows of a Fineco XLSX export, e.g.
		`Periodo Dal: 31/08/2026 Al: 29/11/2026` and `Saldo Finale: 73.352,30`.
		The balance only accounts for the movements already booked.
		"""
		rows = tablib.Dataset().load(bank_file, format='xlsx', headers=False)
		introduction_rows = takewhile(lambda row: row[0] != HEADER_FIRST_COLUMN_LABEL, rows)
		introduction = '\n'.join(map(lambda row: str(row[0]), introduction_rows))

		export_date_match = re.search(r'Periodo Dal: \S+ Al: (\d{2}/\d{2}/\d{4})', introduction)
		balance_match = re.search(r'Saldo Finale: (-?[\d.]+,\d{2})', introduction)

		return {
			'export_date': parse_italian_date(export_date_match.group(1)) if export_date_match else None,
			'balance': parse_italian_amount(balance_match.group(1)) if balance_match else None,
		}

	def read_rows(self, bank_file: FieldFile) -> list[Row]:
		rows_to_skip = self.find_header_row(bank_file)
		all_rows = tablib.Dataset().load(bank_file, format='xlsx', skip_lines=rows_to_skip).dict

		# Filter out rows where Data_Operazione is not a valid date (Fineco uses "-" for authorized but not yet processed
		# transactions)
		return list(filter(lambda row: row.get(HEADER_FIRST_COLUMN_LABEL) != '-', all_rows))

	def to_bank_transaction(self, row: Row, file_import) -> BankTransaction:
		description = clean_description(row['Descrizione_Completa'])
		booking_date = row['Data_Operazione'].date()

		return BankTransaction(
			description=description,
			amount=float(row['Entrate'] or 0) + float(row['Uscite'] or 0),
			transaction_date=BankTransaction.find_transaction_date_in_description(description, booking_date),
			booking_date=booking_date,
			file_import=file_import,
		)
