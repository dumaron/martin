from django.db import transaction as db_transaction
from django.utils import timezone

from core import hkm
from core.hkm.models import CurrentFact
from core.models import Lesson
from core.mutations.sync_generated_flashcards import sync_generated_flashcards
from core.utils.fp import concat, lfilter, lmap, lunique


def complete_lesson(lesson: Lesson, now=None) -> Lesson:
	"""
	Complete a lesson: the facts of its cards join the knowledge base in one transaction, and the generators
	turn them into flashcards, stamped with the time the lesson was completed.

	Facts already known are left out, so that retracting one later doesn't leave a second copy behind.
	Completing a lesson again does nothing.
	"""
	if lesson.completed_at:
		return lesson

	with db_transaction.atomic():
		taught = lunique(map(tuple, concat(lesson.cards.values_list('facts', flat=True))))
		known = set(
			CurrentFact.objects.filter(subject__in=lmap(lambda fact: fact[0], taught)).values_list(
				'subject', 'predicate', 'object'
			)
		)
		facts = lfilter(lambda fact: fact not in known, taught)
		if facts:
			draft = hkm.create_draft_transaction(facts, description=f'Lesson: {lesson.title} ({lesson.deck.name})')
			lesson.transaction = hkm.apply_transaction(draft)

		lesson.completed_at = now or timezone.now()
		lesson.save()
		sync_generated_flashcards(now=lesson.completed_at)
	return lesson
