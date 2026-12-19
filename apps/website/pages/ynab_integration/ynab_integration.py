from django.http import HttpResponseBadRequest
from django.shortcuts import redirect, render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.mutations import sync_ynab_categories, sync_ynab_transactions
from settings import YNAB_PERSONAL_BUDGET_ID, YNAB_SHARED_BUDGET_ID

page = Page(name='ynab_integration_page', base_route='integrations/ynab')


@page.main
def main_render(request):
	"""
	Shows a list of possible operations to sync local database with YNAB APIs
	"""
	return render(
		request,
		'ynab_integration/ynab_integration.html',
		{
			'page_header': page_header(
				'YNAB synchronizations',
				links=[
					connected('Pairing', 'Personal account', 'pair_transactions_page.main_render', kind='personal'),
					connected('Pairing', 'Shared account', 'pair_transactions_page.main_render', kind='shared'),
				],
			)
		},
	)


@page.action('synchronize-categories')
def synchronize_categories(request):
	"""
	Synchronize YNAB categories with local database
	"""
	sync_ynab_categories(YNAB_PERSONAL_BUDGET_ID)
	sync_ynab_categories(YNAB_SHARED_BUDGET_ID)
	return redirect('ynab_integration_page.main_render')


@page.action('sync')
def sync(request):
	"""
	Synchronizes local transactions with the ones in YNAB, taking the latter as a source of truth. Can work both in
	partial mode or "full" mode.
	"""
	sync_mode = request.POST.get('ynab-sync')
	if sync_mode not in ('partial-sync', 'total-sync'):
		return HttpResponseBadRequest('Invalid YNAB sync mode')

	partial_mode = sync_mode == 'partial-sync'

	# Each sync call synchronizes both personal and shared transactions
	sync_ynab_transactions(YNAB_SHARED_BUDGET_ID, partial_mode)
	sync_ynab_transactions(YNAB_PERSONAL_BUDGET_ID, partial_mode)

	return redirect('ynab_integration_page.main_render')
