import datetime as dt
from dataclasses import dataclass
from decimal import Decimal
from operator import attrgetter

from django.db import models
from django.db.models import Min, Sum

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
	Return the balance at the end of each day between start and end, both included. Empty when no export carries a
	balance.
	Bank exports carry the balance of their last day, so the days are walked backwards from the last export: the
	movements of a day are taken out of its balance to get the one of the day before, until an earlier export tells
	its own. When exports and movements disagree, the difference shows up on the day after the earlier export.
	"""
	if not imported_balances:
		return []

	last_import_day = max(imported_balances)
	last_movement_day = max(booked_movements, default=last_import_day)
	if last_movement_day > last_import_day:
		raise ValueError(
			f'Movements booked on {last_movement_day}, after the last known balance of {last_import_day}'
		)

	balance = imported_balances[last_import_day]
	daily_balances = []
	for day in reversed(days_between(start, max(last_import_day, end))):
		balance = imported_balances.get(day, balance)
		daily_balances.append(DailyBalance(day, balance, from_import=day in imported_balances))
		balance -= booked_movements.get(day, Decimal(0))

	return lfilter(lambda daily_balance: daily_balance.day <= end, reversed(daily_balances))


class BankAccount(models.Model):
	id = models.AutoField(primary_key=True)
	name = models.CharField(max_length=256)
	iban = models.CharField(max_length=34)
	personal = models.BooleanField()
	closed_on = models.DateField(null=True, blank=True)

	class Meta:
		db_table = 'bank_accounts'

	def __str__(self):
		return self.name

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

	def is_open_on(self, day: dt.date) -> bool:
		return self.closed_on is None or day < self.closed_on

	def get_daily_balances(self, start: dt.date, end: dt.date) -> list[DailyBalance]:
		"""
		Return the balance of the account at the end of each day between start and end, both included, reconstructed
		from its bank exports and its transactions. A closed account is known to hold nothing from the day it was
		closed.
		"""
		closed_days = days_between(self.closed_on, max(self.closed_on, end)) if self.closed_on else []
		known_balances = self.get_imported_balances() | dict.fromkeys(closed_days, Decimal(0))
		booked_movements = dict(
			BankTransaction.objects.filter(file_import__bank_account=self, duplicate_of__isnull=True)
			.order_by()
			.values('booking_date')
			.annotate(total=Sum('amount'))
			.values_list('booking_date', 'total')
		)

		return reconstruct_daily_balances(known_balances, booked_movements, start, end)


def get_first_booking_day(accounts: list[BankAccount]) -> dt.date | None:
	return BankTransaction.objects.filter(file_import__bank_account__in=accounts).aggregate(
		first=Min('booking_date')
	)['first']


def sum_daily_balances(histories: list[list[DailyBalance]]) -> list[DailyBalance]:
	"""
	Sum, day by day, the balances of several accounts over the same days. Empty when any of them is: the total is
	unknown when the balance of one of its accounts is.
	"""
	return lmap(
		lambda same_day: DailyBalance(
			same_day[0].day,
			sum(map(attrgetter('balance'), same_day), Decimal(0)),
			from_import=all(map(attrgetter('from_import'), same_day)),
		),
		zip(*histories),
	)
