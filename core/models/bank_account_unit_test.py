from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase

from core.models.bank_account import DailyBalance, reconstruct_daily_balances


class ReconstructDailyBalancesTest(SimpleTestCase):
	def test_movements_of_the_export_day_are_already_in_its_balance(self):
		"""The movements of the day of an export are part of its balance: they only count going backwards from it."""
		self.assertEqual(
			reconstruct_daily_balances(
				imported_balances={date(2026, 1, 10): Decimal(1000)},
				booked_movements={date(2026, 1, 10): Decimal(200)},
				start=date(2026, 1, 9),
				end=date(2026, 1, 11),
			),
			[
				DailyBalance(date(2026, 1, 9), Decimal(800), from_import=False),
				DailyBalance(date(2026, 1, 10), Decimal(1000), from_import=True),
				DailyBalance(date(2026, 1, 11), Decimal(1000), from_import=False),
			],
		)

	def test_days_between_two_exports_follow_the_movements(self):
		"""The days between two exports go from one balance to the other through the movements booked in between."""
		self.assertEqual(
			reconstruct_daily_balances(
				imported_balances={date(2026, 1, 10): Decimal(1000), date(2026, 1, 13): Decimal(1150)},
				booked_movements={date(2026, 1, 11): Decimal(-50), date(2026, 1, 13): Decimal(200)},
				start=date(2026, 1, 10),
				end=date(2026, 1, 13),
			),
			[
				DailyBalance(date(2026, 1, 10), Decimal(1000), from_import=True),
				DailyBalance(date(2026, 1, 11), Decimal(950), from_import=False),
				DailyBalance(date(2026, 1, 12), Decimal(950), from_import=False),
				DailyBalance(date(2026, 1, 13), Decimal(1150), from_import=True),
			],
		)

	def test_lost_movement_between_two_exports(self):
		"""
		Two identical expenses of 50 imported as one: both exports keep their balance, and the missing 50 shows up on
		the day after the first one.
		"""
		self.assertEqual(
			reconstruct_daily_balances(
				imported_balances={date(2026, 1, 10): Decimal(1000), date(2026, 1, 13): Decimal(900)},
				booked_movements={date(2026, 1, 11): Decimal(-50)},
				start=date(2026, 1, 10),
				end=date(2026, 1, 13),
			),
			[
				DailyBalance(date(2026, 1, 10), Decimal(1000), from_import=True),
				DailyBalance(date(2026, 1, 11), Decimal(900), from_import=False),
				DailyBalance(date(2026, 1, 12), Decimal(900), from_import=False),
				DailyBalance(date(2026, 1, 13), Decimal(900), from_import=True),
			],
		)

	def test_duplicated_movement_between_two_exports(self):
		"""
		An expense of 50 imported twice: both exports keep their balance, and the 50 in excess shows up on the day
		after the first one.
		"""
		self.assertEqual(
			reconstruct_daily_balances(
				imported_balances={date(2026, 1, 10): Decimal(1000), date(2026, 1, 13): Decimal(950)},
				booked_movements={date(2026, 1, 12): Decimal(-100)},
				start=date(2026, 1, 10),
				end=date(2026, 1, 13),
			),
			[
				DailyBalance(date(2026, 1, 10), Decimal(1000), from_import=True),
				DailyBalance(date(2026, 1, 11), Decimal(1050), from_import=False),
				DailyBalance(date(2026, 1, 12), Decimal(950), from_import=False),
				DailyBalance(date(2026, 1, 13), Decimal(950), from_import=True),
			],
		)

	def test_movement_after_the_last_export_is_an_error(self):
		"""An export carries the balance of its last day, so no movement can be booked after the last balance."""
		with self.assertRaises(ValueError):
			reconstruct_daily_balances(
				imported_balances={date(2026, 1, 10): Decimal(1000)},
				booked_movements={date(2026, 1, 11): Decimal(-50)},
				start=date(2026, 1, 10),
				end=date(2026, 1, 11),
			)
