import datetime as dt
from decimal import Decimal

from django.db import migrations

UNICREDIT_BANK_ACCOUNT_ID = 1
UNICREDIT_LAST_IMPORT_ID = 146
UNICREDIT_LAST_EXPORT_DATE = dt.date(2026, 1, 26)
UNICREDIT_CLOSING_BALANCE = Decimal('27496.18')
UNICREDIT_CLOSING_DATE = dt.date(2026, 1, 28)


def close_unicredit(apps, schema_editor):
	BankAccount = apps.get_model('core', 'BankAccount')
	BankFileImport = apps.get_model('core', 'BankFileImport')

	BankAccount.objects.filter(pk=UNICREDIT_BANK_ACCOUNT_ID, name='Unicredit').update(
		closed_on=UNICREDIT_CLOSING_DATE
	)
	BankFileImport.objects.filter(
		pk=UNICREDIT_LAST_IMPORT_ID, bank_account_id=UNICREDIT_BANK_ACCOUNT_ID, balance__isnull=True
	).update(export_date=UNICREDIT_LAST_EXPORT_DATE, balance=UNICREDIT_CLOSING_BALANCE)


def reopen_unicredit(apps, schema_editor):
	BankAccount = apps.get_model('core', 'BankAccount')
	BankFileImport = apps.get_model('core', 'BankFileImport')

	BankAccount.objects.filter(pk=UNICREDIT_BANK_ACCOUNT_ID, closed_on=UNICREDIT_CLOSING_DATE).update(
		closed_on=None
	)
	BankFileImport.objects.filter(pk=UNICREDIT_LAST_IMPORT_ID, balance=UNICREDIT_CLOSING_BALANCE).update(
		export_date=None, balance=None
	)


class Migration(migrations.Migration):
	dependencies = [
		('core', '0046_bankaccount_closed_on'),
	]

	operations = [
		migrations.RunPython(close_unicredit, reopen_unicredit),
	]
