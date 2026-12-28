from django.db import models

from core.models.flashcard import Flashcard


class Lesson(models.Model):
	deck = models.ForeignKey('core.Deck', on_delete=models.CASCADE, related_name='lessons')
	key = models.SlugField(max_length=100)
	title = models.CharField(max_length=200)
	position = models.PositiveIntegerField()
	completed_at = models.DateTimeField(blank=True, null=True)
	transaction = models.OneToOneField(
		'core.Transaction', on_delete=models.PROTECT, blank=True, null=True, related_name='lesson'
	)

	class Meta:
		db_table = 'lessons'
		ordering = ['position', 'id']
		constraints = [models.UniqueConstraint(fields=['deck', 'key'], name='unique_lesson_key_in_deck')]

	def __str__(self):
		return self.title

	@staticmethod
	def next_to_learn() -> Lesson | None:
		"""
		The first lesson not completed of the deck learned last. When that deck is over, or nothing was learned
		yet, the first one of the oldest deck that still has any.
		"""
		to_learn = Lesson.objects.filter(completed_at=None).order_by('deck_id', 'position', 'id')
		last_learned = Lesson.objects.exclude(completed_at=None).order_by('-completed_at').first()
		same_deck = to_learn.filter(deck_id=last_learned.deck_id).first() if last_learned else None
		return same_deck or to_learn.first()

	def new_flashcards(self) -> models.QuerySet[Flashcard]:
		return Flashcard.objects.filter(generated_at=self.completed_at, archived_at=None).order_by('id')
