from django.db import models
from django.tasks import TaskResultStatus


class JobExecution(models.Model):
	job_path = models.CharField(max_length=255)
	status = models.CharField(max_length=10, choices=TaskResultStatus.choices, default=TaskResultStatus.READY)
	args = models.JSONField(default=list)
	kwargs = models.JSONField(default=dict)
	enqueued_at = models.DateTimeField(auto_now_add=True)
	started_at = models.DateTimeField(null=True, blank=True)
	finished_at = models.DateTimeField(null=True, blank=True)
	return_value = models.JSONField(null=True, blank=True)
	traceback = models.TextField(blank=True)

	class Meta:
		db_table = 'job_executions'

	def __str__(self):
		return f'{self.job_name} - {self.get_status_display()} - {self.enqueued_at:%Y-%m-%d %H:%M}'

	@property
	def job_name(self) -> str:
		return self.job_path.rsplit('.', 1)[-1]

	@property
	def duration_seconds(self) -> float | None:
		if self.started_at is None or self.finished_at is None:
			return None
		return (self.finished_at - self.started_at).total_seconds()

	@property
	def result(self):
		from core.jobs import JOBS

		if self.status != TaskResultStatus.SUCCESSFUL or self.job_name not in JOBS:
			return None
		return JOBS[self.job_name].parse_result(self.return_value)
