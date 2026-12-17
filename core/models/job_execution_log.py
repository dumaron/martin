import logging

from django.db import models


class JobExecutionLog(models.Model):
	class Level(models.IntegerChoices):
		DEBUG = logging.DEBUG
		INFO = logging.INFO
		WARNING = logging.WARNING
		ERROR = logging.ERROR
		CRITICAL = logging.CRITICAL

	execution = models.ForeignKey('core.JobExecution', on_delete=models.CASCADE, related_name='logs')
	level = models.IntegerField(choices=Level.choices)
	message = models.TextField()
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		db_table = 'job_execution_logs'
		ordering = ['id']

	def __str__(self):
		return f'{self.get_level_display()} - {self.message}'
