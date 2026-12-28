from django.db import models

from core.models.lesson import Lesson


class Deck(models.Model):
	key = models.SlugField(max_length=100, unique=True)
	name = models.CharField(max_length=200)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		db_table = 'decks'

	def __str__(self):
		return self.name

	def next_lesson(self) -> Lesson | None:
		return self.lessons.filter(completed_at=None).first()
