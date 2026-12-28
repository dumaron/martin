from django.db import transaction as db_transaction
from django.utils import timezone

from core.models import Flashcard, FlashcardGenerator
from core.utils.fp import lfilter, lmap, separate


def sync_generated_flashcards(now=None):
	"""
	Bring the generated flashcards in line with what the generators produce now.

	There is one card for each structure: cards that are structurally identical but nominally different, that is
	with the same kind and content under different ids, never coexist. When several generators produce the same
	card one of them gets it, and a card made by hand is left as it is.
	"""
	now = now or timezone.now()

	with db_transaction.atomic():
		generators = FlashcardGenerator.objects.order_by('id')
		produced = {
			generator.card_kind().structure(content): (generator, content)
			for generator in generators
			for content in generator.cards()
		}
		active, archived = separate(lambda card: card.archived_at is None, Flashcard.objects.all())

		stale = lfilter(lambda card: card.generated_at and card.structure() not in produced, active)
		Flashcard.objects.filter(id__in=lmap(lambda card: card.id, stale)).update(archived_at=now)

		present = set(map(Flashcard.structure, active))
		revivable = {card.structure(): card for card in archived if card.generated_at}
		revived, new = separate(lambda structure: structure in revivable, sorted(produced.keys() - present))
		for structure in revived:
			Flashcard.objects.filter(id=revivable[structure].id).update(
				archived_at=None, generator=produced[structure][0]
			)
		Flashcard.objects.bulk_create(
			map(
				lambda structure: Flashcard(
					kind=produced[structure][0].kind,
					content=produced[structure][1],
					generator=produced[structure][0],
					generated_at=now,
				),
				new,
			)
		)
