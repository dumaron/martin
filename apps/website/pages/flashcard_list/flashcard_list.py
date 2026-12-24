import django_tables2 as tables
from django.shortcuts import render
from django.utils.html import format_html_join
from django.utils.text import Truncator

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import Flashcard


class FlashcardTable(tables.Table):
	id = tables.LinkColumn('flashcard_upsert_page.main_render', args=[tables.A('pk')], verbose_name='ID')
	question = tables.Column(verbose_name='Card', empty_values=(), orderable=False)
	kind = tables.Column(verbose_name='Kind')
	state = tables.Column(verbose_name='State')
	due = tables.DateTimeColumn(verbose_name='Due', format='Y-m-d H:i')
	tags = tables.Column(verbose_name='Tags', empty_values=(), orderable=False)

	class Meta:
		model = Flashcard
		template_name = 'django_tables2/table.html'
		fields = ('id', 'kind', 'state', 'due')
		sequence = ('id', 'question', 'kind', 'state', 'due', 'tags')

	def render_question(self, record):
		return Truncator(str(record)).chars(80)

	def render_kind(self, record):
		return record.card_kind().label

	def render_state(self, record):
		return record.get_state_display()

	def render_tags(self, record):
		return format_html_join(
			', ', '<a href="?tag={}">{}</a>', map(lambda tag: (tag.name, tag.name), record.tags.all())
		)


page = Page(name='flashcard_list_page', base_route='knowledge/flashcards')


@page.main
def main_render(request):
	tag = request.GET.get('tag') or None

	queryset = Flashcard.objects.filter(archived_at=None).prefetch_related('tags').order_by('due')
	if tag:
		queryset = queryset.filter(tags__name=tag)

	table = FlashcardTable(queryset)
	tables.RequestConfig(request).configure(table)
	return render(
		request,
		'flashcard_list/flashcard_list.html',
		{
			'table': table,
			'tag': tag,
			'page_header': page_header(
				'Flashcards',
				links=[
					connected('Workflow', 'Review', 'flashcard_review_page.main_render'),
					connected('Create', 'Add flashcard', 'flashcard_upsert_page.main_render'),
				],
			),
		},
	)
