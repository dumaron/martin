from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import Lesson
from core.mutations import complete_lesson

page = Page(name='learn_lessons_page', base_route='flows/learn-lessons')


@page.main(['', '<int:lesson_id>/<int?:card_number>'])
def main_render(request, lesson_id=None, card_number=1):
	"""
	Learn the lessons one after the other, a card at a time. Without a lesson it takes the next one to learn.
	A lesson already completed can only be read, so it's shown in its own page.
	"""
	lesson = Lesson.next_to_learn() if lesson_id is None else get_object_or_404(Lesson, pk=lesson_id)
	learned_today = Lesson.objects.filter(completed_at__date=timezone.localdate()).count()
	review_link = connected('Workflow', 'Review flashcards', 'flashcard_review_page.main_render')

	if lesson is None:
		return render(
			request,
			'learn_lessons/no_lessons.html',
			{
				'learned_today': learned_today,
				'page_header': page_header(
					'Learning lessons',
					links=[
						connected('List', 'All decks', 'deck_list_page.main_render'),
						review_link,
						connected('Create', 'Import deck', 'deck_import_page.main_render'),
					],
				),
			},
		)

	if lesson.completed_at:
		return redirect('lesson_detail_page.main_render', lesson.id)

	cards = list(lesson.cards.all())
	if not 1 <= card_number <= len(cards):
		raise Http404('This lesson has no such card')

	return render(
		request,
		'learn_lessons/learn_lessons.html',
		{
			'lesson': lesson,
			'card': cards[card_number - 1],
			'card_number': card_number,
			'card_count': len(cards),
			'learned_today': learned_today,
			'page_header': page_header(
				lesson.title,
				links=[
					connected('Deck', lesson.deck.name, 'deck_detail_page.main_render', lesson.deck_id),
					review_link,
				],
			),
		},
	)


@page.action('complete')
def complete(request):
	"""
	Complete a lesson, then go where the pressed button says: to the next lesson, to the flashcards to review or
	to what the lesson left behind.
	"""
	lesson_id = request.POST.get('lesson_id', '')
	if not lesson_id.isdecimal():
		return HttpResponseBadRequest('Invalid lesson id')

	and_then = request.POST.get('and_then')
	if and_then not in ('learn', 'review', 'stop'):
		return HttpResponseBadRequest('Invalid step after the lesson')

	lesson = complete_lesson(get_object_or_404(Lesson, pk=int(lesson_id)))

	if and_then == 'learn':
		return redirect('learn_lessons_page.main_render')
	elif and_then == 'review':
		return redirect('flashcard_review_page.main_render')
	else:
		return redirect('lesson_detail_page.main_render', lesson.id)
