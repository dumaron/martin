from django.db import migrations

REIMPORTED_COPIES = [
	(2281, 1816),
	(2280, 1815),
	(2279, 1814),
	(2278, 1813),
	(2277, 1812),
	(2275, 1810),
	(2272, 1885),
	(2271, 1884),
	(2624, 2479),
]


def mark_as_duplicates(apps, schema_editor):
	BankTransaction = apps.get_model('core', 'BankTransaction')

	for copy_id, original_id in REIMPORTED_COPIES:
		copy = BankTransaction.objects.select_related('file_import').filter(pk=copy_id).first()
		original = BankTransaction.objects.select_related('file_import').filter(pk=original_id).first()

		if (
			copy is not None
			and original is not None
			and copy.duplicate_of_id is None
			and copy.file_import.bank_account_id == original.file_import.bank_account_id
			and copy.booking_date == original.booking_date
			and copy.amount == original.amount
		):
			copy.duplicate_of = original
			copy.save(update_fields=['duplicate_of'])


def unmark_as_duplicates(apps, schema_editor):
	BankTransaction = apps.get_model('core', 'BankTransaction')

	for copy_id, original_id in REIMPORTED_COPIES:
		BankTransaction.objects.filter(pk=copy_id, duplicate_of_id=original_id).update(duplicate_of=None)


class Migration(migrations.Migration):
	dependencies = [
		('core', '0044_remove_banktransaction_uniqueness'),
	]

	operations = [
		migrations.RunPython(mark_as_duplicates, unmark_as_duplicates),
	]
