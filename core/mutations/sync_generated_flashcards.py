from django.db import transaction as db_transaction
from django.utils import timezone

from core.models import Flashcard, FlashcardGenerator
from core.utils.fp import lfilter, lmap, separate


def sync_generated_flashcards(now=None):
	now = now or timezone.now()

	with db_transaction.atomic():
		generators = FlashcardGenerator.objects.order_by('id')
		produced = {
			generator.card_kind().identity(content): (generator, content)
			for generator in generators
			for content in generator.cards()
		}
		active, archived = separate(lambda card: card.archived_at is None, Flashcard.objects.all())

		stale = lfilter(lambda card: card.generated_at and card.identity() not in produced, active)
		Flashcard.objects.filter(id__in=lmap(lambda card: card.id, stale)).update(archived_at=now)

		present = set(map(Flashcard.identity, active))
		revivable = {card.identity(): card for card in archived if card.generated_at}
		revived, new = separate(lambda identity: identity in revivable, sorted(produced.keys() - present))
		for identity in revived:
			Flashcard.objects.filter(id=revivable[identity].id).update(
				archived_at=None, generator=produced[identity][0]
			)
		Flashcard.objects.bulk_create(
			map(
				lambda identity: Flashcard(
					kind=produced[identity][0].kind,
					content=produced[identity][1],
					generator=produced[identity][0],
					generated_at=now,
				),
				new,
			)
		)
