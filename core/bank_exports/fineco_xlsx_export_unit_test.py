from datetime import date, datetime
from io import BytesIO

from django.test import SimpleTestCase
from openpyxl import Workbook

from core.bank_exports import FinecoXlsxExport
from core.models import BankFileImport


class FinecoXlsxExportHeaderDetectionTest(SimpleTestCase):
	"""Test the find_header_row method of FinecoXlsxExport."""

	def _create_test_xlsx_file(self, header_rows_before_data):
		"""
		Create a test XLSX file with a specified number of introduction rows before the header
		"""
		workbook = Workbook()
		sheet = workbook.active

		# Add introduction rows (e.g., bank info, account info, etc.)
		for i in range(header_rows_before_data):
			sheet.append([f'Introduction row {i + 1}', 'Some data', 'More info'])

		# Add the header row with Data_Operazione
		sheet.append(['Data_Operazione', 'Descrizione_Completa', 'Entrate', 'Uscite'])

		# Add some sample data rows
		sheet.append(['2024-12-01', 'Test Transaction 1', 100.0, 0])
		sheet.append(['2024-12-02', 'Test Transaction 2', 0, -50.0])
		sheet.append(['2024-12-03', 'Test Transaction 3', 75.5, 0])

		# Save to BytesIO
		xlsx_buffer = BytesIO()
		workbook.save(xlsx_buffer)
		xlsx_buffer.seek(0)

		return xlsx_buffer

	def test_find_header_row_without_header(self):
		"""A file without the Data_Operazione header row is rejected as malformed."""
		workbook = Workbook()
		workbook.active.append(['Introduction row 1', 'Some data', 'More info'])
		workbook.active.append(['2024-12-01', 'Test Transaction 1', 100.0, 0])
		xlsx_content = BytesIO()
		workbook.save(xlsx_content)
		xlsx_content.seek(0)

		with self.assertRaisesMessage(Exception, 'Malformed fineco file: no header found'):
			FinecoXlsxExport.find_header_row(xlsx_content)

	def test_find_header_row_with_one_introduction_row(self):
		"""With one introduction row before the header, find_header_row reports 1 row to skip."""
		# Create XLSX file with 1 introduction row
		xlsx_content = self._create_test_xlsx_file(header_rows_before_data=1)

		rows_to_skip = FinecoXlsxExport.find_header_row(xlsx_content)

		# Should return 1: tablib uses intro row as header, finds Data_Operazione at index 0,
		# returns index + 1 = 1 row to skip
		self.assertEqual(rows_to_skip, 1)

	def test_find_header_row_with_nine_introduction_rows(self):
		"""With nine introduction rows before the header, find_header_row reports 9 rows to skip."""
		# Create XLSX file with 9 introduction rows
		xlsx_content = self._create_test_xlsx_file(header_rows_before_data=9)

		rows_to_skip = FinecoXlsxExport.find_header_row(xlsx_content)

		# Should return 9: tablib uses first intro row as header, finds Data_Operazione at index 8,
		# returns index + 1 = 9 rows to skip
		self.assertEqual(rows_to_skip, 9)

	def test_find_header_row_integration_with_read_rows(self):
		"""read_rows skips the introduction rows and returns the 3 data rows, keyed by the header columns."""
		# Create XLSX file with 9 introduction rows (like the old hardcoded value)
		xlsx_content = self._create_test_xlsx_file(header_rows_before_data=9)

		rows = FinecoXlsxExport().read_rows(xlsx_content)

		# Should have 3 data rows (not including header or introduction rows)
		self.assertEqual(len(rows), 3)

		# Verify the first row has the expected structure with Data_Operazione as column header
		self.assertIn('Data_Operazione', rows[0])
		self.assertIn('Descrizione_Completa', rows[0])
		self.assertIn('Entrate', rows[0])
		self.assertIn('Uscite', rows[0])


class FinecoXlsxExportToBankTransactionTest(SimpleTestCase):
	"""Test the to_bank_transaction method of FinecoXlsxExport."""

	def setUp(self):
		self.file_import = BankFileImport()

	def test_to_bank_transaction_with_income_only(self):
		"""A row with only an income becomes a transaction with that amount, and the trimmed description."""
		row = {
			'Descrizione_Completa': '  Test Income Transaction  ',
			'Entrate': 150.75,
			'Uscite': 0,
			'Data_Operazione': datetime(2024, 3, 15),
		}

		transaction = FinecoXlsxExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'Test Income Transaction')
		self.assertEqual(transaction.amount, 150.75)
		self.assertEqual(transaction.booking_date, date(2024, 3, 15))
		self.assertEqual(transaction.file_import, self.file_import)

	def test_to_bank_transaction_with_expense_only(self):
		"""A row with only an expense becomes a transaction with that negative amount."""
		row = {
			'Descrizione_Completa': 'Test Expense Transaction',
			'Entrate': 0,
			'Uscite': -85.30,
			'Data_Operazione': datetime(2024, 3, 20),
		}

		transaction = FinecoXlsxExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'Test Expense Transaction')
		self.assertEqual(transaction.amount, -85.30)
		self.assertEqual(transaction.booking_date, date(2024, 3, 20))
		self.assertEqual(transaction.file_import, self.file_import)

	def test_to_bank_transaction_with_both_values(self):
		"""A row with both an income and an expense gets their sum as amount."""
		row = {
			'Descrizione_Completa': 'Transaction with both values',
			'Entrate': 100.0,
			'Uscite': -25.0,
			'Data_Operazione': datetime(2024, 3, 25),
		}

		transaction = FinecoXlsxExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'Transaction with both values')
		self.assertEqual(transaction.amount, 75.0)  # 100.0 + (-25.0)
		self.assertEqual(transaction.booking_date, date(2024, 3, 25))
		self.assertEqual(transaction.file_import, self.file_import)

	def test_to_bank_transaction_with_zero_values(self):
		"""A row with zero income and zero expense gets a zero amount."""
		row = {
			'Descrizione_Completa': 'Zero amount transaction',
			'Entrate': 0,
			'Uscite': 0,
			'Data_Operazione': datetime(2024, 3, 30),
		}

		transaction = FinecoXlsxExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'Zero amount transaction')
		self.assertEqual(transaction.amount, 0.0)
		self.assertEqual(transaction.booking_date, date(2024, 3, 30))
		self.assertEqual(transaction.file_import, self.file_import)

	def test_to_bank_transaction_with_none_values(self):
		"""A row with empty income and expense cells gets a zero amount."""
		row = {
			'Descrizione_Completa': 'Transaction with None values',
			'Entrate': None,
			'Uscite': None,
			'Data_Operazione': datetime(2024, 4, 1),
		}

		transaction = FinecoXlsxExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'Transaction with None values')
		self.assertEqual(transaction.amount, 0.0)  # None or 0 + None or 0 = 0.0
		self.assertEqual(transaction.booking_date, date(2024, 4, 1))
		self.assertEqual(transaction.file_import, self.file_import)

	def test_to_bank_transaction_with_mixed_none_and_value(self):
		"""A row with an income and an empty expense cell gets the income as amount."""
		row = {
			'Descrizione_Completa': 'Mixed None and value',
			'Entrate': 250.0,
			'Uscite': None,
			'Data_Operazione': datetime(2024, 4, 5),
		}

		transaction = FinecoXlsxExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'Mixed None and value')
		self.assertEqual(transaction.amount, 250.0)  # 250.0 + 0
		self.assertEqual(transaction.booking_date, date(2024, 4, 5))
		self.assertEqual(transaction.file_import, self.file_import)

	def test_to_bank_transaction_strips_whitespace_from_description(self):
		"""Leading, trailing and repeated whitespace in the description is reduced to single spaces."""
		row = {
			'Descrizione_Completa': '   \t  Whitespace    Transaction  \n\t Test  ',
			'Entrate': 100.0,
			'Uscite': 0,
			'Data_Operazione': datetime(2024, 4, 10),
		}

		transaction = FinecoXlsxExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'Whitespace Transaction Test')

	def test_to_bank_transaction_with_decimal_amounts(self):
		"""A row with decimal income and expense gets their sum as amount, to three decimal places."""
		row = {
			'Descrizione_Completa': 'Decimal Transaction',
			'Entrate': 123.456,
			'Uscite': -45.789,
			'Data_Operazione': datetime(2024, 4, 15),
		}

		transaction = FinecoXlsxExport().to_bank_transaction(row, self.file_import)

		self.assertEqual(transaction.description, 'Decimal Transaction')
		self.assertAlmostEqual(transaction.amount, 77.667, places=3)  # 123.456 + (-45.789)
		self.assertEqual(transaction.booking_date, date(2024, 4, 15))
		self.assertEqual(transaction.file_import, self.file_import)
