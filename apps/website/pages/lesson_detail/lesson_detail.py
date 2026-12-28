from django.shortcuts import get_object_or_404, render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import Lesson

page = Page(name='lesson_detail_page', base_route='knowledge/decks/lessons/<int:lesson_id>')


@page.main
def main_render(request, lesson_id):
	lesson = get_object_or_404(Lesson.objects.select_related('deck', 'transaction'), pk=lesson_id)
	workflows = (
		[
			connected('Workflow', 'Learn the next lesson', 'learn_lessons_page.main_render'),
			connected('Workflow', 'Review flashcards', 'flashcard_review_page.main_render'),
		]
		if lesson.completed_at
		else [connected('Workflow', 'Learn this lesson', 'learn_lessons_page.main_render', lesson.id)]
	)
	return render(
		request,
		'lesson_detail/lesson_detail.html',
		{
			'lesson': lesson,
			'cards': lesson.cards.all(),
			'fact_count': lesson.transaction.facts.count() if lesson.transaction else 0,
			'flashcards': lesson.new_flashcards(),
			'page_header': page_header(
				lesson.title,
				links=[
					connected('Deck', lesson.deck.name, 'deck_detail_page.main_render', lesson.deck_id),
					*workflows,
				],
			),
		},
	)
