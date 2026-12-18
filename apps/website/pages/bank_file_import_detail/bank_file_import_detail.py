import django_tables2 as tables
from django.shortcuts import get_object_or_404, render

from apps.website.components.page_header import action, connected, page_header
from apps.website.pages.page import Page
from core.models import BankFileImport, BankTransaction


class BankTransactionTable(tables.Table):
	id = tables.LinkColumn('bank_transaction_detail_page.main_render', args=[tables.A('pk')], verbose_name='ID')
	description = tables.Column(verbose_name='Description')
	date = tables.DateColumn(verbose_name='Date', format='Y-m-d')
	amount = tables.Column(verbose_name='Amount')
	duplicate_of = tables.LinkColumn(
		verbose_name='Duplicate of?',
		accessor='duplicate_of',
		default='',
		viewname='bank_transaction_detail_page.main_render',
		args=[tables.A('duplicate_of.pk')],
		text=lambda record: f'BT-{record.duplicate_of.pk}' if record.duplicate_of else '',
	)

	class Meta:
		model = BankTransaction
		template_name = 'django_tables2/table.html'
		fields = ('id', 'description', 'date', 'amount', 'duplicate_of')


page = Page(
	name='bank_file_import_detail_page', base_route='models/bank-file-import/<int:bank_file_import_id>'
)


@page.main
def main_render(request, bank_file_import_id):
	bank_file_import = get_object_or_404(BankFileImport, pk=bank_file_import_id)
	bank_transactions = BankTransaction.objects.filter(file_import=bank_file_import).order_by('-date')

	time_window_days = 0
	first_transaction = bank_transactions.first()
	last_transaction = bank_transactions.last()
	if first_transaction and last_transaction:
		time_window_days = (first_transaction.date - last_transaction.date).days

	bank_transactions_table = BankTransactionTable(bank_transactions)
	tables.RequestConfig(request, paginate=False).configure(bank_transactions_table)
	return render(
		request,
		'bank_file_import_detail/bank_file_import_detail.html',
		{
			'bank_file_import': bank_file_import,
			'bank_transactions_table': bank_transactions_table,
			'first_transaction': first_transaction,
			'last_transaction': last_transaction,
			'time_window_days': time_window_days,
			'page_header': page_header(
				f'Bank file import #{bank_file_import.id}',
				links=[connected('List', 'All bank imports', 'bank_file_import_list_page.main_render')],
				actions=[action('Import another file', 'upload', 'bank_export_import_page.main_render')],
			),
		},
	)
