from django.db import models


class LessonCard(models.Model):
	lesson = models.ForeignKey('core.Lesson', on_delete=models.CASCADE, related_name='cards')
	position = models.PositiveIntegerField()
	text = models.TextField()
	image = models.FileField(upload_to='lesson_cards/', blank=True)
	latitude = models.FloatField(blank=True, null=True)
	longitude = models.FloatField(blank=True, null=True)
	facts = models.JSONField(default=list)

	class Meta:
		db_table = 'lesson_cards'
		ordering = ['position', 'id']

	def __str__(self):
		return self.text
