from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.website.pages.bank_export_import.bank_export_import import (
	CREDEM_BANK_ACCOUNT_ID,
	FINECO_BANK_ACCOUNT_ID,
)
from core.models import BankAccount, BankFileImport, BankTransaction
from core.tests.base import FileCleanupTestCase

FIXTURES = Path(settings.BASE_DIR) / 'core' / 'models' / 'bank_file_import_fixtures'


class ImportBankExportTest(FileCleanupTestCase):
	def setUp(self):
		self.client.force_login(User.objects.create_user(username='tester'))
		self.fineco_account = BankAccount.objects.create(
			id=FINECO_BANK_ACCOUNT_ID, name='Fineco', iban='IT00X0000000000000000000002', personal=True
		)
		self.credem_account = BankAccount.objects.create(
			id=CREDEM_BANK_ACCOUNT_ID, name='Credem', iban='IT00X0000000000000000000003', personal=False
		)
		self.url = reverse('import_bank_export_page.actions.import_bank_export')

	def upload_fixture(self, file_name):
		with open(FIXTURES / file_name, 'rb') as fixture:
			return self.client.post(self.url, {'bank_file': fixture})

	def test_fineco_export(self):
		"""An .xlsx upload becomes a Fineco import linked to the Fineco account, with its transactions, and opens its detail page."""
		response = self.upload_fixture('fineco_export.xlsx')

		bank_file_import = BankFileImport.objects.get()
		self.assertEqual(bank_file_import.file_type, BankFileImport.FileType.FINECO_BANK_ACCOUNT_XLSX_EXPORT)
		self.assertEqual(bank_file_import.bank_account, self.fineco_account)
		self.assertEqual(BankTransaction.objects.filter(file_import=bank_file_import).count(), 5)
		self.assertRedirects(
			response,
			reverse('bank_file_import_detail_page.main_render', kwargs={'bank_file_import_id': bank_file_import.id}),
			fetch_redirect_response=False,
		)

	def test_credem_export(self):
		"""A .csv upload becomes a Credem import linked to the Credem account, with its transactions."""
		self.upload_fixture('credem_export.csv')

		bank_file_import = BankFileImport.objects.get()
		self.assertEqual(bank_file_import.file_type, BankFileImport.FileType.CREDEM_CSV_EXPORT)
		self.assertEqual(bank_file_import.bank_account, self.credem_account)
		self.assertEqual(BankTransaction.objects.filter(file_import=bank_file_import).count(), 4)

	def test_unsupported_extension(self):
		"""An upload with an extension of no known export shows the form error and imports nothing."""
		response = self.client.post(self.url, {'bank_file': SimpleUploadedFile('export.pdf', b'not an export')})

		self.assertEqual(response.status_code, 200)
		self.assertContains(response, 'Unsupported file extension')
		self.assertFalse(BankFileImport.objects.exists())
