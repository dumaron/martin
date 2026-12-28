from datetime import datetime

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Case, DateTimeField, F, Q, When
from django.db.models.functions import TruncDay
from django.utils import timezone
from taggit.managers import TaggableManager

from core.models.flashcard_kind import KINDS, TEXT, FlashcardKind


class Flashcard(models.Model):
	# Integer values mirror fsrs.State exactly
	class State(models.IntegerChoices):
		LEARNING = 1
		REVIEW = 2
		RELEARNING = 3

	kind = models.CharField(max_length=40, default=TEXT.name)
	content = models.JSONField()
	tags = TaggableManager(blank=True)
	created_at = models.DateTimeField(auto_now_add=True)
	generator = models.ForeignKey(
		'core.FlashcardGenerator', on_delete=models.SET_NULL, blank=True, null=True, related_name='flashcards'
	)
	generated_at = models.DateTimeField(blank=True, null=True)
	archived_at = models.DateTimeField(blank=True, null=True)

	# FSRS scheduling state, a column-per-field mirror of fsrs.Card.
	# The defaults reproduce a brand-new fsrs.Card(): Learning state, step 0, no stability/difficulty
	# yet, due immediately, never reviewed. `step` is None once the card graduates to Review state.
	state = models.IntegerField(choices=State.choices, default=State.LEARNING)
	step = models.IntegerField(blank=True, null=True, default=0)
	stability = models.FloatField(blank=True, null=True)
	difficulty = models.FloatField(blank=True, null=True)
	due = models.DateTimeField(default=timezone.now, db_index=True)
	last_review = models.DateTimeField(blank=True, null=True)

	class Meta:
		db_table = 'flashcards'
		constraints = [
			models.UniqueConstraint(
				fields=['kind', 'content'],
				condition=Q(archived_at=None),
				name='no_structurally_identical_flashcards',
			)
		]

	def __str__(self):
		return self.card_kind().title(self.content)

	def clean(self):
		if self.kind not in KINDS:
			raise ValidationError({'kind': f'Unknown flashcard kind: {self.kind}'})
		if self.content is not None:
			self.card_kind().clean(self.content)

	def card_kind(self) -> FlashcardKind:
		return KINDS[self.kind]

	def structure(self) -> str:
		return self.card_kind().structure(self.content)

	def structurally_identical(self) -> models.QuerySet[Flashcard]:
		return Flashcard.objects.filter(kind=self.kind, content=self.content, archived_at=None).exclude(pk=self.pk)

	@staticmethod
	def due_now(now=None) -> models.QuerySet[Flashcard]:
		"""
		Cards reviewable right now, most overdue first.

		Learning/relearning cards have minute-scale due times and must respect them exactly: that is
		what makes a failed card reappear within the same review session. Review cards get
		datetime-precise due dates from FSRS, but Anki-style we treat them with day granularity: a
		review card due at 22:00 today is already reviewable this morning.
		"""
		now = now or timezone.now()
		return Flashcard.objects.filter(
			Q(due__lte=now) | Q(state=Flashcard.State.REVIEW, due__date__lte=now.date()), archived_at=None
		).order_by('due', 'id')

	@staticmethod
	def next_due_at(now=None) -> datetime | None:
		"""
		When the next card becomes reviewable, or None if nothing is scheduled ahead.

		`unlock` is the moment a card enters `due_now`: its exact due time for learning and relearning
		cards, the start of its due date for review cards. Expressing the rule as an annotation keeps the
		countdown shown on the review page from drifting away from the availability query.
		"""
		now = now or timezone.now()

		return (
			Flashcard.objects.filter(archived_at=None)
			.annotate(
				unlock=Case(
					When(state=Flashcard.State.REVIEW, then=TruncDay('due')),
					default=F('due'),
					output_field=DateTimeField(),
				)
			)
			.filter(unlock__gt=now)
			.order_by('unlock')
			.values_list('unlock', flat=True)
			.first()
		)
