import datetime as dt
from decimal import Decimal
from functools import reduce

from django.db.models import Sum

from core.constants import UNICREDIT_BANK_ACCOUNT_ID, UNICREDIT_CLOSING_DATE
from core.models.bank_account import BankAccount, DailyBalance, reconstruct_daily_balances
from core.models.bank_transaction import BankTransaction
from core.utils.fp import lfilter

CLOSING_TRANSFER_MARKER = 'TRSALDO'


class BankAccountPot:
	"""
	A group of bank accounts seen as a single pot of money, like all the personal ones: money moved from one account
	of the pot to another is neither earned nor spent.

	Unicredit, whose balance is never read from a bank export, held money until UNICREDIT_CLOSING_DATE, when its
	balance was moved to Fineco. Only the receiving side of that closing transfer (`TRSALDO`) reaches Martin, so it is
	left out of the movements of the pot.
	"""

	def __init__(self, accounts: list[BankAccount]):
		self.accounts = accounts
		self.in_use = lfilter(lambda account: account.id != UNICREDIT_BANK_ACCOUNT_ID, accounts)
		self.imported_balances = {account: account.get_imported_balances() for account in self.in_use}

	def get_holders_on(self, day: dt.date) -> list[BankAccount]:
		"""
		Return the accounts of the pot holding money at the end of the given day.
		"""
		return self.accounts if day < UNICREDIT_CLOSING_DATE else self.in_use

	def get_first_known_day(self) -> dt.date | None:
		return min(filter(None, map(BankAccount.get_first_known_day, self.accounts)), default=None)

	def get_daily_balances(self, start: dt.date, end: dt.date) -> list[DailyBalance]:
		"""
		Return the balance of the whole pot at the end of each day between start and end, both included.
		A day has a balance read from bank exports only when every account in use has been exported that day and
		Unicredit holds no money anymore. Empty when no such day exists.
		"""
		first_trusted_day = UNICREDIT_CLOSING_DATE if self.in_use != self.accounts else dt.date.min
		exported_by_all_in_use = reduce(
			lambda days, account: days & self.imported_balances[account].keys(),
			self.in_use[1:],
			set(self.imported_balances[self.in_use[0]]) if self.in_use else set(),
		)
		imported_balances = {
			day: sum((self.imported_balances[account][day] for account in self.in_use), Decimal(0))
			for day in exported_by_all_in_use
			if day >= first_trusted_day
		}

		booked_movements: dict[dt.date, Decimal] = dict(
			BankTransaction.objects.filter(
				file_import__bank_account__in=self.accounts,
				duplicate_of__isnull=True,
			)
			.exclude(description__contains=CLOSING_TRANSFER_MARKER)
			.order_by()
			.values('booking_date')
			.annotate(total=Sum('amount'))
			.values_list('booking_date', 'total')
		)

		return reconstruct_daily_balances(imported_balances, booked_movements, start, end)
