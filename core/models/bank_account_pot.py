import datetime as dt
from decimal import Decimal
from functools import reduce

from django.db.models import Max, Sum

from core.models.bank_account import BankAccount, DailyBalance, reconstruct_daily_balances
from core.models.bank_transaction import BankTransaction
from core.utils.fp import lfilter, separate

CLOSING_TRANSFER_MARKER = 'TRSALDO'


class BankAccountPot:
	"""
	A group of bank accounts seen as a single pot of money, like all the personal ones: money moved from one account
	of the pot to another is neither earned nor spent.

	An account whose balance is never read from a bank export is considered retired: it held money until the day its
	balance was moved to another account of the pot, which is the first closing transfer (`TRSALDO`) booked on or
	after its last movement, or that last movement itself when no closing transfer is found. Only the receiving side
	of a closing transfer reaches Martin, so those transfers are left out of the movements of the pot.
	"""

	def __init__(self, accounts: list[BankAccount]):
		self.accounts = accounts
		self.imported_balances = {account: account.get_imported_balances() for account in accounts}
		in_use, not_exported = separate(lambda account: self.imported_balances[account], accounts)
		self.in_use = in_use
		self.retirement_days = {
			account: retirement_day
			for account in not_exported
			if (retirement_day := self.find_retirement_day(account)) is not None
		}

	def find_retirement_day(self, account: BankAccount) -> dt.date | None:
		last_movement_day = BankTransaction.objects.filter(file_import__bank_account=account).aggregate(
			last=Max('booking_date')
		)['last']
		if last_movement_day is None:
			return None

		closing_transfer = (
			BankTransaction.objects.filter(
				file_import__bank_account__in=self.accounts,
				booking_date__gte=last_movement_day,
				description__contains=CLOSING_TRANSFER_MARKER,
			)
			.exclude(file_import__bank_account=account)
			.order_by('booking_date')
			.first()
		)
		return closing_transfer.booking_date if closing_transfer else last_movement_day

	def get_holders_on(self, day: dt.date) -> list[BankAccount]:
		"""
		Return the accounts of the pot holding money at the end of the given day.
		"""
		return lfilter(
			lambda account: account in self.in_use or day < self.retirement_days.get(account, dt.date.min),
			self.accounts,
		)

	def get_first_known_day(self) -> dt.date | None:
		return min(filter(None, map(BankAccount.get_first_known_day, self.accounts)), default=None)

	def get_daily_balances(self, start: dt.date, end: dt.date) -> list[DailyBalance]:
		"""
		Return the balance of the whole pot at the end of each day between start and end, both included.
		A day has a balance read from bank exports only when every account in use has been exported that day and no
		retired account holds money anymore. Empty when no such day exists.
		"""
		last_retirement_day = max(self.retirement_days.values(), default=dt.date.min)
		exported_by_all_in_use = reduce(
			lambda days, account: days & self.imported_balances[account].keys(),
			self.in_use[1:],
			set(self.imported_balances[self.in_use[0]]) if self.in_use else set(),
		)
		imported_balances = {
			day: sum((self.imported_balances[account][day] for account in self.in_use), Decimal(0))
			for day in exported_by_all_in_use
			if day >= last_retirement_day
		}

		booked_movements: dict[dt.date, Decimal] = dict(
			BankTransaction.objects.filter(
				file_import__bank_account__in=[*self.in_use, *self.retirement_days],
				duplicate_of__isnull=True,
			)
			.exclude(description__contains=CLOSING_TRANSFER_MARKER)
			.order_by()
			.values('booking_date')
			.annotate(total=Sum('amount'))
			.values_list('booking_date', 'total')
		)

		return reconstruct_daily_balances(imported_balances, booked_movements, start, end)
