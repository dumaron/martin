from django.db import models

from core.bank_exports import BankExport, CredemCsvExport, FinecoXlsxExport
from core.models.bank_transaction import BankTransaction
from core.utils.fp import lmap

BANK_EXPORTS: dict[str, BankExport] = {
	'FINECO_BANK_ACCOUNT_XLSX_EXPORT': FinecoXlsxExport(),
	'CREDEM_CSV_EXPORT': CredemCsvExport(),
}


class BankFileImport(models.Model):
	class FileType(models.TextChoices):
		UNICREDIT_BANK_ACCOUNT_CSV_EXPORT = 'UNICREDIT_BANK_ACCOUNT_CSV_EXPORT'
		FINECO_BANK_ACCOUNT_XLSX_EXPORT = 'FINECO_BANK_ACCOUNT_XLSX_EXPORT'
		UNICREDIT_DEBIT_CARD_CSV_EXPORT = 'UNICREDIT_DEBIT_CARD_CSV_EXPORT'
		CREDEM_CSV_EXPORT = 'CREDEM_CSV_EXPORT'

	id = models.AutoField(primary_key=True)
	file_type = models.CharField(max_length=255, choices=FileType)
	bank_file = models.FileField(upload_to='uploads/')
	bank_account = models.ForeignKey('BankAccount', on_delete=models.PROTECT)

	# The day this file has been imported into Martin
	import_date = models.DateTimeField(auto_now_add=True)

	# The day this file has been exported from the bank. Ideally the same it has been imported here - at least in prod
	export_date = models.DateField(null=True, blank=True)

	# The balance of the bank account at the time of import
	balance = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

	class Meta:
		db_table = 'bank_file_imports'

	def __str__(self):
		return f'{self.import_date} - {self.file_type}'

	def save(self, *args, **kwargs):
		imported = super().save(*args, **kwargs)

		bank_export = BANK_EXPORTS[self.file_type]

		summary = bank_export.read_summary(self.bank_file)
		self.export_date = summary['export_date']
		self.balance = summary['balance']
		super().save(update_fields=['export_date', 'balance'])

		# When saving, we want it to create many single transactions entries as per file
		rows = bank_export.read_rows(self.bank_file)
		bank_transactions = lmap(lambda row: bank_export.to_bank_transaction(row, self), rows)

		# Given that we have a unique constraint based on SQL based on description, date and amount, the already-imported
		# transactions will trigger an error. However, by using `ignore_conflicts`, we can just simulate a behavior where
		# the duplicates are just skipped
		BankTransaction.objects.bulk_create(bank_transactions, ignore_conflicts=True)
		return imported
