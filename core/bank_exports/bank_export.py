import datetime as dt
from decimal import Decimal
from typing import Any, Protocol, TypedDict

from django.db.models.fields.files import FieldFile

from core.models.bank_transaction import BankTransaction

type Row = dict[str, Any]


class ExportSummary(TypedDict):
	export_date: dt.date | None
	balance: Decimal | None


def fix_italian_floating_point(string: str) -> str:
	return string.replace('.', '').replace(',', '.')


def parse_italian_date(string: str) -> dt.date:
	return dt.datetime.strptime(string, '%d/%m/%Y').date()


def parse_italian_amount(string: str) -> Decimal:
	return Decimal(fix_italian_floating_point(string))


class BankExport(Protocol):
	bank_name: str
	file_extension: str

	def read_summary(self, bank_file: FieldFile) -> ExportSummary: ...

	def read_rows(self, bank_file: FieldFile) -> list[Row]: ...

	def to_bank_transaction(self, row: Row, file_import) -> BankTransaction: ...
