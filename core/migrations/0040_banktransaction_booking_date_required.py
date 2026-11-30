from django.db import migrations, models


class Migration(migrations.Migration):
	dependencies = [
		('core', '0039_remove_banktransaction_value_date'),
	]

	operations = [
		migrations.RemoveConstraint(
			model_name='banktransaction',
			name='bank-transaction-has-a-date',
		),
		migrations.AlterField(
			model_name='banktransaction',
			name='booking_date',
			field=models.DateField(),
		),
	]
