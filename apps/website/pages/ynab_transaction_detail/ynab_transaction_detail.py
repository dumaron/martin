from django.shortcuts import get_object_or_404, render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import BankTransaction, YnabTransaction
from core.utils.fp import lmap


def _header(ynab_transaction):
	bank_transactions = BankTransaction.objects.filter(matched_ynab_transaction=ynab_transaction).order_by('id')
	return page_header(
		str(ynab_transaction),
		links=lmap(
			lambda bank_transaction: connected(
				'Bank transaction',
				f'#{bank_transaction.id}',
				'bank_transaction_detail_page.main_render',
				bank_transaction.id,
			),
			bank_transactions,
		),
	)


page = Page(
	name='ynab_transaction_detail_page', base_route='models/ynab-transaction/<str:ynab_transaction_id>'
)


@page.main
def main_render(request, ynab_transaction_id):
	ynab_transaction = get_object_or_404(YnabTransaction, pk=ynab_transaction_id)
	return render(
		request,
		'ynab_transaction_detail/ynab_transaction_detail.html',
		{'ynab_transaction': ynab_transaction, 'page_header': _header(ynab_transaction)},
	)
