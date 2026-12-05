from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from core.models import BankAccount, BankFileImport, BankTransaction


class BankTransactionGetPotentialDuplicateTest(TestCase):
	"""Test the get_potential_duplicate method of BankTransaction model."""

	def setUp(self):
		"""Set up test data."""
		# Create a test bank account
		self.bank_account = BankAccount.objects.create(
			name='Test Bank Account', iban='IT60X0542811101000000123456', personal=True
		)

		# Create a mock CSV file for testing
		test_csv_content = 'Data;Descrizione;Importo\n2024-01-15;Test transaction;100.50'
		mock_file = SimpleUploadedFile('test_import.csv', test_csv_content.encode('utf-8'), content_type='text/csv')

		# Mock the file processing to avoid actual file operations during testing
		with patch.object(BankFileImport, 'get_file_rows', return_value=[]):
			self.file_import = BankFileImport.objects.create(
				file_type=BankFileImport.FileType.CREDEM_CSV_EXPORT, bank_file=mock_file, bank_account=self.bank_account
			)

	def test_get_potential_duplicate_returns_none_when_no_duplicates(self):
		"""Test that get_potential_duplicate returns None when no duplicates exist."""
		transaction = BankTransaction.objects.create(
			description='Test Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
		)

		result = transaction.get_potential_duplicate()

		self.assertIsNone(result)

	def test_get_potential_duplicate_returns_transaction_when_exact_match_exists(self):
		"""Test that get_potential_duplicate returns a transaction when exact match exists (same amount, date, different description)."""
		# Create first transaction
		transaction1 = BankTransaction.objects.create(
			description='Original Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
			paired_on=timezone.now(),
		)

		# Create second transaction with same amount and date but different description
		transaction2 = BankTransaction.objects.create(
			description='Different Transaction Name',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
		)

		result = transaction2.get_potential_duplicate()

		# Should return the first transaction as potential duplicate
		self.assertEqual(result, transaction1)

	def test_get_potential_duplicate_returns_none_when_only_amount_matches(self):
		"""Test that get_potential_duplicate returns None when only amount matches but date differs."""
		# Create first transaction
		BankTransaction.objects.create(
			description='Original Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
			paired_on=timezone.now(),
		)

		# Create second transaction with same amount but different date
		transaction2 = BankTransaction.objects.create(
			description='Different Transaction',
			booking_date=date(2024, 1, 16),  # Different date
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
		)

		result = transaction2.get_potential_duplicate()

		# Should return None since date differs
		self.assertIsNone(result)

	def test_get_potential_duplicate_returns_none_when_only_date_matches(self):
		"""Test that get_potential_duplicate returns None when only date matches but amount differs."""
		# Create first transaction
		BankTransaction.objects.create(
			description='Original Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
			paired_on=timezone.now(),
		)

		# Create second transaction with same date but different amount
		transaction2 = BankTransaction.objects.create(
			description='Different Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('200.75'),  # Different amount
			file_import=self.file_import,
			bank_account=self.bank_account,
		)

		result = transaction2.get_potential_duplicate()

		# Should return None since amount differs
		self.assertIsNone(result)

	def test_get_potential_duplicate_returns_first_match_when_multiple_duplicates_exist(self):
		"""Test that get_potential_duplicate returns first match when multiple duplicates exist."""
		# Create first transaction
		transaction1 = BankTransaction.objects.create(
			description='First Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
			paired_on=timezone.now(),
		)

		# Create second transaction with same amount and date
		BankTransaction.objects.create(
			description='Second Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
			paired_on=timezone.now(),
		)

		# Create third transaction with same amount and date
		transaction3 = BankTransaction.objects.create(
			description='Third Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
		)

		result = transaction3.get_potential_duplicate()

		# Should return the first transaction (first match)
		self.assertEqual(result, transaction1)

	def test_get_potential_duplicate_works_across_different_bank_accounts(self):
		"""Test that get_potential_duplicate works across different bank accounts."""
		# Create second bank account
		bank_account2 = BankAccount.objects.create(
			name='Second Bank Account', iban='IT60X0542811101000000654321', personal=True
		)

		# Create transaction in first bank account
		transaction1 = BankTransaction.objects.create(
			description='Transaction Bank 1',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=self.bank_account,
			paired_on=timezone.now(),
		)

		# Create transaction in second bank account with same amount and date
		transaction2 = BankTransaction.objects.create(
			description='Transaction Bank 2',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			bank_account=bank_account2,
		)

		result = transaction2.get_potential_duplicate()

		# Should find the transaction from the other bank account
		self.assertEqual(result, transaction1)


class BankTransactionFromFinecoXslxRowTest(TestCase):
	"""Test the from_fineco_bank_account_xslx_row static method of BankTransaction model."""

	def setUp(self):
		self.bank_account = BankAccount.objects.create(
			name='Fineco', iban='IT00X0000000000000000000002', personal=True
		)

		# Create a mock XLSX file for testing
		test_xlsx_content = b'Test XLSX content'
		mock_file = SimpleUploadedFile(
			'test_fineco.xlsx',
			test_xlsx_content,
			content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
		)

		# Mock the file processing to avoid actual file operations during testing
		with (
			patch.object(BankFileImport, 'get_file_rows', return_value=[]),
			patch.object(BankFileImport, '_read_fineco_export_summary', return_value=(None, None)),
		):
			self.file_import = BankFileImport.objects.create(
				file_type=BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT,
				bank_file=mock_file,
				bank_account=self.bank_account,
			)

	def test_from_fineco_bank_account_xslx_row_with_income_only(self):
		"""A row with only an income becomes a transaction with that amount, the trimmed description and the Fineco account."""
		row = {
			'Descrizione_Completa': '  Test Income Transaction  ',
			'Entrate': 150.75,
			'Uscite': 0,
			'Data_Operazione': datetime(2024, 3, 15),
		}

		transaction = BankTransaction.from_fineco_bank_account_xslx_row(row, self.file_import)

		self.assertEqual(transaction.description, 'Test Income Transaction')
		self.assertEqual(transaction.amount, 150.75)
		self.assertEqual(transaction.booking_date, date(2024, 3, 15))
		self.assertEqual(transaction.file_import, self.file_import)
		self.assertEqual(transaction.bank_account_id, self.bank_account.id)

	def test_from_fineco_bank_account_xslx_row_with_expense_only(self):
		"""A row with only an expense becomes a transaction with that negative amount."""
		row = {
			'Descrizione_Completa': 'Test Expense Transaction',
			'Entrate': 0,
			'Uscite': -85.30,
			'Data_Operazione': datetime(2024, 3, 20),
		}

		transaction = BankTransaction.from_fineco_bank_account_xslx_row(row, self.file_import)

		self.assertEqual(transaction.description, 'Test Expense Transaction')
		self.assertEqual(transaction.amount, -85.30)
		self.assertEqual(transaction.booking_date, date(2024, 3, 20))
		self.assertEqual(transaction.file_import, self.file_import)
		self.assertEqual(transaction.bank_account_id, self.bank_account.id)

	def test_from_fineco_bank_account_xslx_row_with_both_values(self):
		"""A row with both an income and an expense gets their sum as amount."""
		row = {
			'Descrizione_Completa': 'Transaction with both values',
			'Entrate': 100.0,
			'Uscite': -25.0,
			'Data_Operazione': datetime(2024, 3, 25),
		}

		transaction = BankTransaction.from_fineco_bank_account_xslx_row(row, self.file_import)

		self.assertEqual(transaction.description, 'Transaction with both values')
		self.assertEqual(transaction.amount, 75.0)  # 100.0 + (-25.0)
		self.assertEqual(transaction.booking_date, date(2024, 3, 25))
		self.assertEqual(transaction.file_import, self.file_import)
		self.assertEqual(transaction.bank_account_id, self.bank_account.id)

	def test_from_fineco_bank_account_xslx_row_with_zero_values(self):
		"""A row with zero income and zero expense gets a zero amount."""
		row = {
			'Descrizione_Completa': 'Zero amount transaction',
			'Entrate': 0,
			'Uscite': 0,
			'Data_Operazione': datetime(2024, 3, 30),
		}

		transaction = BankTransaction.from_fineco_bank_account_xslx_row(row, self.file_import)

		self.assertEqual(transaction.description, 'Zero amount transaction')
		self.assertEqual(transaction.amount, 0.0)
		self.assertEqual(transaction.booking_date, date(2024, 3, 30))
		self.assertEqual(transaction.file_import, self.file_import)
		self.assertEqual(transaction.bank_account_id, self.bank_account.id)

	def test_from_fineco_bank_account_xslx_row_with_none_values(self):
		"""A row with empty income and expense cells gets a zero amount."""
		row = {
			'Descrizione_Completa': 'Transaction with None values',
			'Entrate': None,
			'Uscite': None,
			'Data_Operazione': datetime(2024, 4, 1),
		}

		transaction = BankTransaction.from_fineco_bank_account_xslx_row(row, self.file_import)

		self.assertEqual(transaction.description, 'Transaction with None values')
		self.assertEqual(transaction.amount, 0.0)  # None or 0 + None or 0 = 0.0
		self.assertEqual(transaction.booking_date, date(2024, 4, 1))
		self.assertEqual(transaction.file_import, self.file_import)
		self.assertEqual(transaction.bank_account_id, self.bank_account.id)

	def test_from_fineco_bank_account_xslx_row_with_mixed_none_and_value(self):
		"""A row with an income and an empty expense cell gets the income as amount."""
		row = {
			'Descrizione_Completa': 'Mixed None and value',
			'Entrate': 250.0,
			'Uscite': None,
			'Data_Operazione': datetime(2024, 4, 5),
		}

		transaction = BankTransaction.from_fineco_bank_account_xslx_row(row, self.file_import)

		self.assertEqual(transaction.description, 'Mixed None and value')
		self.assertEqual(transaction.amount, 250.0)  # 250.0 + 0
		self.assertEqual(transaction.booking_date, date(2024, 4, 5))
		self.assertEqual(transaction.file_import, self.file_import)
		self.assertEqual(transaction.bank_account_id, self.bank_account.id)

	def test_from_fineco_bank_account_xslx_row_strips_whitespace_from_description(self):
		"""Leading, trailing and repeated whitespace in the description is reduced to single spaces."""
		row = {
			'Descrizione_Completa': '   \t  Whitespace    Transaction  \n\t Test  ',
			'Entrate': 100.0,
			'Uscite': 0,
			'Data_Operazione': datetime(2024, 4, 10),
		}

		transaction = BankTransaction.from_fineco_bank_account_xslx_row(row, self.file_import)

		self.assertEqual(transaction.description, 'Whitespace Transaction Test')

	def test_from_fineco_bank_account_xslx_row_with_decimal_amounts(self):
		"""A row with decimal income and expense gets their sum as amount, to three decimal places."""
		row = {
			'Descrizione_Completa': 'Decimal Transaction',
			'Entrate': 123.456,
			'Uscite': -45.789,
			'Data_Operazione': datetime(2024, 4, 15),
		}

		transaction = BankTransaction.from_fineco_bank_account_xslx_row(row, self.file_import)

		self.assertEqual(transaction.description, 'Decimal Transaction')
		self.assertAlmostEqual(transaction.amount, 77.667, places=3)  # 123.456 + (-45.789)
		self.assertEqual(transaction.booking_date, date(2024, 4, 15))
		self.assertEqual(transaction.file_import, self.file_import)
		self.assertEqual(transaction.bank_account_id, self.bank_account.id)
