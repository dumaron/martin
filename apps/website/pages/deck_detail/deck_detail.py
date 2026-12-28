import django_tables2 as tables
from django.shortcuts import get_object_or_404, render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import Deck, Lesson


class LessonTable(tables.Table):
	title = tables.LinkColumn('lesson_detail_page.main_render', args=[tables.A('pk')], verbose_name='Lesson')
	completed_at = tables.DateTimeColumn(verbose_name='Completed', format='Y-m-d H:i')

	class Meta:
		model = Lesson
		template_name = 'django_tables2/table.html'
		fields = ('title', 'completed_at')
		orderable = False


page = Page(name='deck_detail_page', base_route='knowledge/decks/<int:deck_id>')


@page.main
def main_render(request, deck_id):
	deck = get_object_or_404(Deck, pk=deck_id)
	next_lesson = deck.next_lesson()
	next_links = (
		[connected('Workflow', f'Learn {next_lesson.title}', 'learn_lessons_page.main_render', next_lesson.id)]
		if next_lesson
		else []
	)
	table = LessonTable(deck.lessons.all())
	tables.RequestConfig(request).configure(table)
	return render(
		request,
		'deck_detail/deck_detail.html',
		{
			'table': table,
			'page_header': page_header(
				deck.name, links=[connected('List', 'All decks', 'deck_list_page.main_render'), *next_links]
			),
		},
	)
