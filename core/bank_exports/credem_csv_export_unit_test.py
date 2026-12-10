from datetime import date

from django.test import SimpleTestCase

from core.bank_exports import CredemCsvExport
from core.models import BankFileImport


class CredemCsvExportToBankTransactionTest(SimpleTestCase):
	"""Test the to_bank_transaction method of CredemCsvExport."""

	def setUp(self):
		self.file_import = BankFileImport()

	def credem_row(self, description: str, amount: str, booking_date: str = '30/10/2026') -> dict[str, str]:
		return {'Data contabile': booking_date, 'Importo': amount, 'Descrizione:': description}

	def test_to_bank_transaction_with_income(self):
		"""An income row becomes a transaction with that amount, its booking date and its import."""
		row = self.credem_row('BONIFICO A CREDITO ROSSI MARIO', '150,75', booking_date='15/03/2024')

		transaction = CredemCsvExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'BONIFICO A CREDITO ROSSI MARIO')
		self.assertEqual(transaction.amount, 150.75)
		self.assertEqual(transaction.booking_date, date(2024, 3, 15))
		self.assertEqual(transaction.file_import, self.file_import)

	def test_to_bank_transaction_with_expense(self):
		"""An expense row becomes a transaction with that negative amount."""
		transaction = CredemCsvExport().to_bank_transaction(
			self.credem_row('PAGAMENTO', '-85,30'), self.file_import
		)

		self.assertEqual(transaction.amount, -85.30)

	def test_to_bank_transaction_with_thousands_separator(self):
		"""An amount written with the Italian thousands separator is read as a single number."""
		transaction = CredemCsvExport().to_bank_transaction(
			self.credem_row('BONIFICO', '-1.234,56'), self.file_import
		)

		self.assertEqual(transaction.amount, -1234.56)

	def test_to_bank_transaction_with_empty_amount(self):
		"""A row with an empty amount gets a zero amount."""
		transaction = CredemCsvExport().to_bank_transaction(self.credem_row('COMMISSIONI', ''), self.file_import)

		self.assertEqual(transaction.amount, 0.0)

	def test_to_bank_transaction_collapses_whitespace_in_description(self):
		"""Leading, trailing and repeated whitespace in the description is reduced to single spaces."""
		transaction = CredemCsvExport().to_bank_transaction(
			self.credem_row('  BONIFICO A CREDITO      ROSSI MARIO     RIF. 0000000000  ', '2.000,00'),
			self.file_import,
		)

		self.assertEqual(transaction.description, 'BONIFICO A CREDITO ROSSI MARIO RIF. 0000000000')

	def test_to_bank_transaction_with_date_in_description(self):
		"""A card payment gets the date written in its description as transaction date."""
		transaction = CredemCsvExport().to_bank_transaction(
			self.credem_row(
				'PAGAMENTO DEBINT PAGAMENTO CARTA DI DEBITO INTERNAZIONALE 537572******0000 -28/10/26-19:33 ROSSI',
				'-122,02',
			),
			self.file_import,
		)

		self.assertEqual(transaction.transaction_date, date(2026, 10, 28))
		self.assertEqual(transaction.booking_date, date(2026, 10, 30))

	def test_to_bank_transaction_without_date_in_description(self):
		"""A row with no date in its description has no transaction date."""
		transaction = CredemCsvExport().to_bank_transaction(
			self.credem_row('BONIFICO A CREDITO ROSSI MARIO', '2.000,00'), self.file_import
		)

		self.assertIsNone(transaction.transaction_date)
