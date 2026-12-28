from functools import partial
from itertools import starmap

from django.db import transaction as db_transaction

from core.decks import CardContent, DeckContent, DeckFile
from core.models import Deck, FlashcardGenerator, Lesson, LessonCard
from core.mutations.sync_generated_flashcards import sync_generated_flashcards
from core.utils.fp import lmap


def _delete_images(images):
	for image in images:
		LessonCard.image.field.storage.delete(image)


def _build_card(deck_file: DeckFile, lesson: Lesson, position: int, card: CardContent) -> LessonCard:
	return LessonCard(
		lesson=lesson,
		position=position,
		text=card.text,
		image=deck_file.read_image(card.image) if card.image else '',
		latitude=card.location.latitude if card.location else None,
		longitude=card.location.longitude if card.location else None,
		facts=card.facts,
	)


def _replace_lessons(deck: Deck, deck_file: DeckFile) -> None:
	to_do = deck.lessons.filter(completed_at=None)
	old_images = list(
		LessonCard.objects.filter(lesson__in=to_do).exclude(image='').values_list('image', flat=True)
	)
	db_transaction.on_commit(lambda: _delete_images(old_images))
	to_do.delete()

	completed = set(deck.lessons.values_list('key', flat=True))
	for position, content in enumerate(deck_file.content.lessons):
		if content.key not in completed:
			lesson = Lesson.objects.create(deck=deck, key=content.key, title=content.title, position=position)
			LessonCard.objects.bulk_create(starmap(partial(_build_card, deck_file, lesson), enumerate(content.cards)))


def _replace_generators(deck: Deck, content: DeckContent) -> None:
	deck.generators.exclude(name__in=lmap(lambda generator: generator.name, content.generators)).delete()
	for generator in content.generators:
		FlashcardGenerator.objects.update_or_create(
			deck=deck, name=generator.name, defaults=generator.model_dump(exclude={'name'})
		)


def import_deck(deck_file: DeckFile) -> Deck:
	"""
	Create a deck from its file, or bring an already imported one (same key) up to date with it.

	Lessons already completed stay as they are: their facts are in the knowledge base. Everything else follows
	the file, so the lessons and generators it no longer has are deleted.
	"""
	content = deck_file.content
	with db_transaction.atomic():
		deck, _ = Deck.objects.update_or_create(key=content.key, defaults={'name': content.name})
		_replace_lessons(deck, deck_file)
		_replace_generators(deck, content)
		sync_generated_flashcards()
	return deck
