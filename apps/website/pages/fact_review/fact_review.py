from django.shortcuts import get_object_or_404, redirect, render

from apps.website.components.knowledge_graph import review_graph
from apps.website.components.page_header import action, connected, page_header
from apps.website.pages.page import Page
from core import hkm
from core.hkm.models import Transaction
from core.mutations import sync_generated_flashcards


def _header(transaction):
	edit_actions = (
		[]
		if transaction.applied_at
		else [
			action(
				'Edit draft', 'edit', 'knowledge_transaction_upsert_page.main_render', transaction_id=transaction.id
			)
		]
	)
	return page_header(
		'Review draft',
		links=[connected('List', 'Entities', 'entity_list_page.main_render')],
		actions=edit_actions,
	)


page = Page(name='fact_review_page', base_route='knowledge/transactions/<int:transaction_id>')


@page.main('review')
def main_render(request, transaction_id):
	transaction = get_object_or_404(Transaction, pk=transaction_id)
	review = hkm.review_transaction(transaction.id)
	return render(
		request,
		'fact_review/fact_review.html',
		{
			'transaction': transaction,
			'review': review,
			'knowledge_graph': review_graph(review),
			'page_header': _header(transaction),
		},
	)


@page.action('apply')
def apply_draft(request, transaction_id):
	transaction = get_object_or_404(Transaction, pk=transaction_id)
	hkm.apply_transaction(transaction)
	sync_generated_flashcards()
	return redirect('entity_list_page.main_render')


@page.action('discard')
def discard_draft(request, transaction_id):
	transaction = get_object_or_404(Transaction, pk=transaction_id)
	hkm.discard_draft(transaction)
	return redirect('knowledge_transaction_upsert_page.main_render')
