from uuid import UUID

from pydantic import BaseModel, Field


class ExternalYnabTransaction(BaseModel):
	id: str
	date: str = Field(..., pattern=r'^\d{4}-\d{2}-\d{2}$')
	amount: float
	memo: str | None = None
	approved: bool
	cleared: str = Field(..., pattern='^(cleared|uncleared|reconciled)$')
	flag_color: str | None = Field(None, pattern='^(red|orange|yellow|green|blue|purple)$')
	flag_name: str | None = None
	account_id: UUID | None = None
	payee_id: UUID | None = None
	category_id: UUID | None = None
	transfer_account_id: UUID | None = None
	transfer_transaction_id: str | None = None
	matched_transaction_id: str | None = None
	import_id: str | None = None
	import_payee_name: str | None = None
	import_payee_original: str | None = None
	debt_transaction_type: str | None = Field(
		None, pattern='^(payment|refund|fee|interest|escrow|balanceAdjustment|credit|charge)$'
	)
	deleted: bool


# List validators --
class YnabTransactionListData(BaseModel):
	transactions: list[ExternalYnabTransaction]
	server_knowledge: int = Field(..., description='Server knowledge number for delta updates')


class YnabTransactionListResponse(BaseModel):
	data: YnabTransactionListData = Field(..., description='YNAB /transactions response data')


# Creation validators --
class YnabTransactionCreationData(BaseModel):
	transaction: ExternalYnabTransaction


class YnabTransactionCreationResponse(BaseModel):
	data: YnabTransactionCreationData = Field(..., description='YNAB /transactions/{id} response data')
