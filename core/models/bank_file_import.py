from operator import attrgetter

from django.db import models
from django.db import transaction as db_transaction

from core.bank_exports import BankExport, CredemCsvExport, FinecoXlsxExport
from core.models.bank_transaction import BankTransaction
from core.utils.fp import juxt, lfilter, lmap, pipe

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

	@db_transaction.atomic
	def save(self, *args, **kwargs):
		super().save(*args, **kwargs)

		bank_export = BANK_EXPORTS[self.file_type]

		summary = bank_export.read_summary(self.bank_file)
		self.export_date = summary['export_date']
		self.balance = summary['balance']
		super().save(update_fields=['export_date', 'balance'])

		# When saving, create all bank transactions that have not already been imported
		pipe(
			self.bank_file,
			bank_export.read_rows,
			lmap(lambda row: bank_export.to_bank_transaction(row, self)),
			self.exclude_already_imported,
			BankTransaction.objects.bulk_create,
		)

	# Some time ago I made the assumption each bank transaction came with a unique set of (description, booking_date,
	# amount) tuple. This assumption was useful because whenever a bank export is imported, all the transactions that
	# overlapped because already previously imported were skipped. Simple and elegant.
	#
	# Unfortunately the assumption turned out to be false. A real-world example are Parma's bus ticketing system: if
	# I buy two tickets the same day the export will contain two identical rows which represents two actual different
	# events. So we need to get smarter because just checking for uniqueness is not enough.
	#
	# Claude suggests another scenario too: imagine importing transactions on one day that contains one instance of a
	# specific triplet, and then the same day another triplet with same values appear: in the next import both would
	# be skipped, but that would be a mistake because only the first instance has already been imported.
	#
	# I don't think that's how it works, so I'll use this opportunity to clarify the current mental model: when a
	# bank saves transactions with a "booking" date, then all the transactions for that day have already been
	# received and handled by the bank.
	#
	# This means a new way of reasoning about transactions with same values and overlapping imports can be: skip
	# transactions import if there is already at least one instance of the same triplet coming from a previous export.
	# If not, the same export can create all the transactions with same values as different rows, and that is fine.
	# (Hope you can see now how the UNIQUE constraint was wrong).
	#
	# This has also impact on the "duplicate" scenario, when transactions description might change between two
	# export, causing a duplicate representation of the same event in Martin. Given the uniqueness is gone, finding
	# duplicates in a scenario where there are already two equal triplets in the same day... is not trivial. But
	# I'll avoid thinking too much about it since I don't think the case will occur.
	#
	# I'll add a note to work on a monitor for such cases, could be a nice future feature.
	def exclude_already_imported(self, bank_transactions: list[BankTransaction]) -> list[BankTransaction]:
		"""
		Given a list of *unsaved* bank transactions, filters out those that have already been imported.
		The check on previous imports is done by looking at other transactions with the same import key.
		"""
		if not bank_transactions:
			return []

		booking_time_window = pipe(
			bank_transactions,
			lmap(attrgetter('booking_date')),
			juxt(min, max),
		)

		already_imported_keys = pipe(
			BankTransaction.objects.filter(
				file_import__bank_account=self.bank_account,
				booking_date__range=booking_time_window,
			),
			lmap(BankTransaction.get_import_key),
		)

		return lfilter(lambda t: t.get_import_key() not in already_imported_keys, bank_transactions)
