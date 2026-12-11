import datetime as dt
from dataclasses import dataclass
from decimal import Decimal
from itertools import accumulate

from django.db import models
from django.db.models import Min

from core.models.bank_transaction import BankTransaction
from core.utils.fp import lfilter, lmap


@dataclass(frozen=True)
class DailyBalance:
	day: dt.date
	balance: Decimal
	from_import: bool


def days_between(start: dt.date, end: dt.date) -> list[dt.date]:
	return lmap(lambda offset: start + dt.timedelta(days=offset), range((end - start).days + 1))


def reconstruct_daily_balances(
	imported_balances: dict[dt.date, Decimal],
	booked_movements: dict[dt.date, Decimal],
	start: dt.date,
	end: dt.date,
) -> list[DailyBalance]:
	"""
	Return the balance at the end of each day between start and end, both included.
	The balance read from a bank export is trusted over the transactions, which historically contain mistakes:
	any other day is reconstructed from the closest previous export, adding the movements booked since then.
	Days before the first export are reconstructed backwards from it. Empty when no export carries a balance.
	"""
	if not imported_balances:
		return []

	def movements_on(day: dt.date) -> Decimal:
		return booked_movements.get(day, Decimal(0))

	def next_day(previous: DailyBalance, day: dt.date) -> DailyBalance:
		if day in imported_balances:
			return DailyBalance(day, imported_balances[day], from_import=True)
		return DailyBalance(day, previous.balance + movements_on(day), from_import=False)

	def previous_day(following: DailyBalance, day: dt.date) -> DailyBalance:
		return DailyBalance(day, following.balance - movements_on(following.day), from_import=False)

	first_import_day = min(imported_balances)
	first_import = DailyBalance(first_import_day, imported_balances[first_import_day], from_import=True)

	from_first_import_onwards = list(
		accumulate(days_between(first_import_day + dt.timedelta(days=1), end), next_day, initial=first_import)
	)
	before_first_import = list(
		accumulate(
			reversed(days_between(start, first_import_day - dt.timedelta(days=1))),
			previous_day,
			initial=first_import,
		)
	)[1:]

	return lfilter(
		lambda daily_balance: start <= daily_balance.day <= end,
		[*reversed(before_first_import), *from_first_import_onwards],
	)


class BankAccount(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=256)
	iban = models.CharField(max_length=34)
	personal = models.BooleanField()

	class Meta:
		db_table = 'bank_accounts'

	def __str__(self):
		return self.name

	def get_first_known_day(self) -> dt.date | None:
		"""
		Return the first day anything is known of the account: its first booked transaction or its first export.
		"""
		first_booking_day = BankTransaction.objects.filter(file_import__bank_account=self).aggregate(
			first=Min('booking_date')
		)['first']
		first_export_day = self.bankfileimport_set.aggregate(first=Min('export_date'))['first']

		return min(filter(None, (first_booking_day, first_export_day)), default=None)

	def get_imported_balances(self) -> dict[dt.date, Decimal]:
		"""
		Return the balances read from the bank exports of the account, by export day. The latest import wins on days
		exported more than once.
		"""
		return dict(
			self.bankfileimport_set.filter(balance__isnull=False, export_date__isnull=False)
			.order_by('export_date', 'import_date')
			.values_list('export_date', 'balance')
		)
