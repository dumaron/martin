import django.db.models.deletion
from django.db import migrations, models

BANK_ACCOUNT_ID_BY_FILE_TYPE = {
	'UNICREDIT_BANK_ACCOUNT_CSV_EXPORT': 1,
	'UNICREDIT_DEBIT_CARD_CSV_EXPORT': 1,
	'FINECO_BANK_ACCOUNT_XLSX_EXPORT': 2,
	'CREDEM_CSV_EXPORT': 3,
}


def fill_bank_account(apps, schema_editor):
	BankFileImport = apps.get_model('core', 'BankFileImport')
	for file_type, bank_account_id in BANK_ACCOUNT_ID_BY_FILE_TYPE.items():
		BankFileImport.objects.filter(file_type=file_type).update(bank_account_id=bank_account_id)


class Migration(migrations.Migration):
	dependencies = [
		('core', '0041_bankfileimport_export_date_and_balance'),
	]

	operations = [
		migrations.AddField(
			model_name='bankfileimport',
			name='bank_account',
			field=models.ForeignKey(
				null=True, on_delete=django.db.models.deletion.PROTECT, to='core.bankaccount'
			),
		),
		migrations.RunPython(fill_bank_account, migrations.RunPython.noop),
		migrations.AlterField(
			model_name='bankfileimport',
			name='bank_account',
			field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='core.bankaccount'),
		),
	]
