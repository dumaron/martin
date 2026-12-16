from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from core.bank_exports import CredemCsvExport
from core.models import BankAccount, BankFileImport, BankTransaction


class BankTransactionGetPotentialDuplicatesTest(TestCase):
	"""Test the get_potential_duplicates method of BankTransaction model."""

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
		with patch.object(CredemCsvExport, 'read_rows', return_value=[]):
			self.file_import = BankFileImport.objects.create(
				file_type=BankFileImport.FileType.CREDEM_CSV_EXPORT, bank_file=mock_file, bank_account=self.bank_account
			)

	def test_get_potential_duplicates_returns_nothing_when_no_duplicates(self):
		"""Test that get_potential_duplicates returns an empty list when no duplicates exist."""
		transaction = BankTransaction.objects.create(
			description='Test Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
		)

		result = transaction.get_potential_duplicates()

		self.assertEqual(result, [])

	def test_get_potential_duplicates_returns_transaction_when_exact_match_exists(self):
		"""Test that get_potential_duplicates returns a transaction when exact match exists (same amount, date, different description)."""
		# Create first transaction
		transaction1 = BankTransaction.objects.create(
			description='Original Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			paired_on=timezone.now(),
		)

		# Create second transaction with same amount and date but different description
		transaction2 = BankTransaction.objects.create(
			description='Different Transaction Name',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
		)

		result = transaction2.get_potential_duplicates()

		# Should return the first transaction as potential duplicate
		self.assertEqual(result, [transaction1])

	def test_get_potential_duplicates_returns_nothing_when_only_amount_matches(self):
		"""Test that get_potential_duplicates returns an empty list when only amount matches but date differs."""
		# Create first transaction
		BankTransaction.objects.create(
			description='Original Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			paired_on=timezone.now(),
		)

		# Create second transaction with same amount but different date
		transaction2 = BankTransaction.objects.create(
			description='Different Transaction',
			booking_date=date(2024, 1, 16),  # Different date
			amount=Decimal('100.50'),
			file_import=self.file_import,
		)

		result = transaction2.get_potential_duplicates()

		# Should return nothing since date differs
		self.assertEqual(result, [])

	def test_get_potential_duplicates_returns_nothing_when_only_date_matches(self):
		"""Test that get_potential_duplicates returns an empty list when only date matches but amount differs."""
		# Create first transaction
		BankTransaction.objects.create(
			description='Original Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			paired_on=timezone.now(),
		)

		# Create second transaction with same date but different amount
		transaction2 = BankTransaction.objects.create(
			description='Different Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('200.75'),  # Different amount
			file_import=self.file_import,
		)

		result = transaction2.get_potential_duplicates()

		# Should return nothing since amount differs
		self.assertEqual(result, [])

	def test_get_potential_duplicates_returns_every_match_when_multiple_duplicates_exist(self):
		"""Test that get_potential_duplicates returns every match, paired or not, when multiple duplicates exist."""
		# Create first transaction
		transaction1 = BankTransaction.objects.create(
			description='First Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			paired_on=timezone.now(),
		)

		# Create second transaction with same amount and date
		transaction2 = BankTransaction.objects.create(
			description='Second Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
		)

		# Create third transaction with same amount and date
		transaction3 = BankTransaction.objects.create(
			description='Third Transaction',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
		)

		result = transaction3.get_potential_duplicates()

		# Should return both transactions, in creation order
		self.assertEqual(result, [transaction1, transaction2])

	def test_get_potential_duplicates_works_across_different_bank_accounts(self):
		"""Test that get_potential_duplicates works across different bank accounts."""
		# Create second bank account
		bank_account2 = BankAccount.objects.create(
			name='Second Bank Account', iban='IT60X0542811101000000654321', personal=True
		)
		file_import2 = BankFileImport.objects.bulk_create(
			[
				BankFileImport(
					file_type=BankFileImport.FileType.CREDEM_CSV_EXPORT,
					bank_file='uploads/export.csv',
					bank_account=bank_account2,
				)
			]
		)[0]

		# Create transaction in first bank account
		transaction1 = BankTransaction.objects.create(
			description='Transaction Bank 1',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=self.file_import,
			paired_on=timezone.now(),
		)

		# Create transaction in second bank account with same amount and date
		transaction2 = BankTransaction.objects.create(
			description='Transaction Bank 2',
			booking_date=date(2024, 1, 15),
			amount=Decimal('100.50'),
			file_import=file_import2,
		)

		result = transaction2.get_potential_duplicates()

		# Should find the transaction from the other bank account
		self.assertEqual(result, [transaction1])
