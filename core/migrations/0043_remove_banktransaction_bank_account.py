import django.db.models.deletion
from django.db import migrations, models
from django.db.models import OuterRef, Subquery


def fill_bank_account_from_file_import(apps, schema_editor):
	BankTransaction = apps.get_model('core', 'BankTransaction')
	BankFileImport = apps.get_model('core', 'BankFileImport')
	BankTransaction.objects.update(
		bank_account_id=Subquery(BankFileImport.objects.filter(id=OuterRef('file_import_id')).values('bank_account_id'))
	)


class Migration(migrations.Migration):
	dependencies = [
		('core', '0042_bankfileimport_bank_account'),
	]

	operations = [
		migrations.AlterField(
			model_name='banktransaction',
			name='bank_account',
			field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, to='core.bankaccount'),
		),
		migrations.RunPython(migrations.RunPython.noop, fill_bank_account_from_file_import),
		migrations.RemoveField(
			model_name='banktransaction',
			name='bank_account',
		),
	]
