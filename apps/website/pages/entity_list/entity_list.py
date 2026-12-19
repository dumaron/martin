from django.shortcuts import render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core import hkm

page = Page(name='entity_list_page', base_route='knowledge/entities')


@page.main
def main_render(request):
	return render(
		request,
		'entity_list/entity_list.html',
		{
			'entities': hkm.get_all_entities(),
			'page_header': page_header(
				'Entities',
				links=[connected('Create', 'Add knowledge transaction', 'knowledge_transaction_upsert_page.main_render')],
			),
		},
	)
