from django.shortcuts import get_object_or_404, render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import BankTransaction


def _header(bank_transaction):
	file_import = bank_transaction.file_import
	ynab_transaction = bank_transaction.matched_ynab_transaction
	return page_header(
		f'Bank transaction #{bank_transaction.id}',
		links=[
			connected('List', 'All bank transactions', 'bank_transaction_list_page.main_render'),
			connected(
				'Bank file import', f'#{file_import.id}', 'bank_file_import_detail_page.main_render', file_import.id
			),
			*(
				[
					connected(
						'YNAB transaction',
						str(ynab_transaction),
						'ynab_transaction_detail_page.main_render',
						ynab_transaction.id,
					)
				]
				if ynab_transaction
				else []
			),
		],
	)


page = Page(
	name='bank_transaction_detail_page', base_route='models/bank-transaction/<int:bank_transaction_id>'
)


@page.main
def main_render(request, bank_transaction_id):
	bank_transaction = get_object_or_404(
		BankTransaction.objects.select_related('file_import__bank_account'), pk=bank_transaction_id
	)
	return render(
		request,
		'bank_transaction_detail/bank_transaction_detail.html',
		{'bank_transaction': bank_transaction, 'page_header': _header(bank_transaction)},
	)
