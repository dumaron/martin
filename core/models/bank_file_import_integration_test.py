from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.core.files import File
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import load_workbook

from core.models import BankAccount, BankFileImport, BankTransaction
from core.tests.base import FileCleanupTestCase

FIXTURES = Path(__file__).parent / 'bank_file_import_fixtures'
MORTGAGE_ROW = b'27/10/2026;27/10/2026;-744,50;-744,50;EUR;AUT;-;15;PDMUP;RATA MUTUO;-\n'


class BankFileImportSaveTest(FileCleanupTestCase):
	def setUp(self):
		self.bank_account = BankAccount.objects.create(
			name='Personal', iban='IT00X0000000000000000000002', personal=True
		)

	def import_fixture(self, file_name, file_type):
		with open(FIXTURES / file_name, 'rb') as fixture:
			return BankFileImport.objects.create(
				file_type=file_type, bank_file=File(fixture, name=file_name), bank_account=self.bank_account
			)

	def import_credem_content(self, content, bank_account=None):
		return BankFileImport.objects.create(
			file_type=BankFileImport.FileType.CREDEM_CSV_EXPORT,
			bank_file=SimpleUploadedFile('credem_export.csv', content),
			bank_account=bank_account or self.bank_account,
		)

	def test_fineco_export(self):
		"""A Fineco export stores its Data_Operazione as booking date and the date in the description as transaction date, skipping the rows not yet booked."""
		self.import_fixture('fineco_export.xlsx', BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT)

		self.assertEqual(
			list(
				BankTransaction.objects.order_by('booking_date', 'amount').values_list(
					'transaction_date', 'booking_date', 'date', 'amount'
				)
			),
			[
				(date(2026, 10, 12), date(2026, 10, 14), date(2026, 10, 12), Decimal('-50.00')),
				(date(2026, 10, 23), date(2026, 10, 23), date(2026, 10, 23), Decimal('-150.00')),
				(date(2026, 10, 27), date(2026, 10, 27), date(2026, 10, 27), Decimal('2500.50')),
				(date(2026, 10, 26), date(2026, 10, 28), date(2026, 10, 26), Decimal('-2.00')),
				(None, date(2026, 11, 5), date(2026, 11, 5), Decimal('-3.95')),
			],
		)

	def test_credem_export(self):
		"""A Credem export stores its Data contabile as booking date, the date in the description as transaction date, and collapses the spaces of the description."""
		self.import_fixture('credem_export.csv', BankFileImport.FileType.CREDEM_CSV_EXPORT)

		self.assertEqual(
			list(
				BankTransaction.objects.order_by('booking_date', 'amount').values_list(
					'transaction_date', 'booking_date', 'date', 'amount'
				)
			),
			[
				(None, date(2026, 8, 6), date(2026, 8, 6), Decimal('-1608.90')),
				(None, date(2026, 10, 27), date(2026, 10, 27), Decimal('-744.50')),
				(date(2026, 10, 28), date(2026, 10, 30), date(2026, 10, 28), Decimal('-122.02')),
				(None, date(2026, 10, 30), date(2026, 10, 30), Decimal('2000.00')),
			],
		)
		self.assertEqual(
			BankTransaction.objects.get(amount=Decimal('-122.02')).description,
			'PAGAMENTO DEBINT PAGAMENTO CARTA DI DEBITO INTERNAZIONALE 537572******0000 -28/10/26-19:33 ROSSI '
			'AMAZON* B27GE7IZ4 LUXEMBOU',
		)

	def test_fineco_export_imported_twice(self):
		"""Importing the same Fineco export twice adds no transaction the second time."""
		self.import_fixture('fineco_export.xlsx', BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT)
		self.import_fixture('fineco_export.xlsx', BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT)

		self.assertEqual(BankTransaction.objects.count(), 5)

	def test_credem_export_imported_twice(self):
		"""Importing the same Credem export twice adds no transaction the second time."""
		self.import_fixture('credem_export.csv', BankFileImport.FileType.CREDEM_CSV_EXPORT)
		self.import_fixture('credem_export.csv', BankFileImport.FileType.CREDEM_CSV_EXPORT)

		self.assertEqual(BankTransaction.objects.count(), 4)

	def test_identical_rows_in_one_export(self):
		"""Two identical rows of the same export are both stored, and importing that export again adds neither."""
		content = (FIXTURES / 'credem_export.csv').read_bytes().replace(MORTGAGE_ROW, MORTGAGE_ROW * 2)

		self.import_credem_content(content)
		self.assertEqual(BankTransaction.objects.filter(description='RATA MUTUO').count(), 2)

		self.import_credem_content(content)
		self.assertEqual(BankTransaction.objects.filter(description='RATA MUTUO').count(), 2)
		self.assertEqual(BankTransaction.objects.count(), 5)

	def test_identical_rows_after_one_already_imported(self):
		"""A row already imported by a previous export skips every identical row of the next one, as a booked day is complete."""
		content = (FIXTURES / 'credem_export.csv').read_bytes()

		self.import_credem_content(content)
		self.import_credem_content(content.replace(MORTGAGE_ROW, MORTGAGE_ROW * 2))

		self.assertEqual(BankTransaction.objects.filter(description='RATA MUTUO').count(), 1)

	def test_same_export_in_another_bank_account(self):
		"""Transactions already imported for one bank account are still imported for another one."""
		other_bank_account = BankAccount.objects.create(
			name='Shared', iban='IT00X0000000000000000000003', personal=False
		)
		content = (FIXTURES / 'credem_export.csv').read_bytes()

		self.import_credem_content(content)
		self.import_credem_content(content, other_bank_account)

		self.assertEqual(BankTransaction.objects.filter(file_import__bank_account=other_bank_account).count(), 4)

	def test_export_without_transactions(self):
		"""An export with no transaction imports nothing."""
		content = (FIXTURES / 'credem_export.csv').read_bytes()
		heading_and_columns = b''.join(content.splitlines(keepends=True)[:12])

		self.import_credem_content(heading_and_columns)

		self.assertEqual(BankTransaction.objects.count(), 0)

	def test_fineco_export_summary(self):
		"""A Fineco export stores the end of its period as export date and its final balance."""
		file_import = self.import_fixture(
			'fineco_export.xlsx', BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT
		)

		file_import.refresh_from_db()
		self.assertEqual((file_import.export_date, file_import.balance), (date(2026, 11, 22), Decimal('1000.00')))

	def test_credem_export_summary(self):
		"""A Credem export stores its balance date as export date and its booked balance."""
		file_import = self.import_fixture('credem_export.csv', BankFileImport.FileType.CREDEM_CSV_EXPORT)

		file_import.refresh_from_db()
		self.assertEqual((file_import.export_date, file_import.balance), (date(2026, 10, 31), Decimal('1000.00')))

	def test_fineco_export_negative_balance(self):
		"""A negative Fineco final balance is stored as negative."""
		workbook = load_workbook(FIXTURES / 'fineco_export.xlsx')
		workbook.active['A5'] = 'Saldo Finale: -1.234,56'
		xlsx_buffer = BytesIO()
		workbook.save(xlsx_buffer)

		file_import = BankFileImport.objects.create(
			file_type=BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT,
			bank_file=SimpleUploadedFile('fineco_export.xlsx', xlsx_buffer.getvalue()),
			bank_account=self.bank_account,
		)

		file_import.refresh_from_db()
		self.assertEqual(file_import.balance, Decimal('-1234.56'))

	def test_credem_export_negative_balance(self):
		"""A negative Credem booked balance is stored as negative."""
		content = (
			(FIXTURES / 'credem_export.csv')
			.read_bytes()
			.replace(b'Saldo contabile:;1.000,00', b'Saldo contabile:;-1.234,56')
		)

		file_import = BankFileImport.objects.create(
			file_type=BankFileImport.FileType.CREDEM_CSV_EXPORT,
			bank_file=SimpleUploadedFile('credem_export.csv', content),
			bank_account=self.bank_account,
		)

		file_import.refresh_from_db()
		self.assertEqual(file_import.balance, Decimal('-1234.56'))
