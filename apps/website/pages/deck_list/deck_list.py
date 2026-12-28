import django_tables2 as tables
from django.db.models import Count
from django.shortcuts import render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import Deck


class DeckTable(tables.Table):
	name = tables.LinkColumn('deck_detail_page.main_render', args=[tables.A('pk')], verbose_name='Deck')
	lesson_count = tables.Column(verbose_name='Lessons')
	completed_count = tables.Column(verbose_name='Completed')
	updated_at = tables.DateTimeColumn(verbose_name='Last import', format='Y-m-d H:i')

	class Meta:
		model = Deck
		template_name = 'django_tables2/table.html'
		fields = ('name', 'lesson_count', 'completed_count', 'updated_at')


page = Page(name='deck_list_page', base_route='knowledge/decks')


@page.main
def main_render(request):
	decks = Deck.objects.annotate(
		lesson_count=Count('lessons'), completed_count=Count('lessons__completed_at')
	).order_by('name')
	table = DeckTable(decks)
	tables.RequestConfig(request).configure(table)
	return render(
		request,
		'deck_list/deck_list.html',
		{
			'table': table,
			'page_header': page_header(
				'Decks',
				links=[
					connected('Workflow', 'Learn the next lesson', 'learn_lessons_page.main_render'),
					connected('Create', 'Import deck', 'deck_import_page.main_render'),
				],
			),
		},
	)
