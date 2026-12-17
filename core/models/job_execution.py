from django.tasks import TaskResultStatus
from django_tasks_db.models import DBTaskResult


class JobExecution(DBTaskResult):
	class Meta:
		proxy = True
		verbose_name = 'job execution'
		verbose_name_plural = 'job executions'

	def __str__(self):
		return f'{self.task_name} - {self.get_status_display()} - {self.enqueued_at:%Y-%m-%d %H:%M}'

	@property
	def duration_seconds(self) -> float | None:
		if self.started_at is None or self.finished_at is None:
			return None
		return (self.finished_at - self.started_at).total_seconds()

	@property
	def result(self):
		from core.jobs import JOBS

		if self.status != TaskResultStatus.SUCCESSFUL or self.task_name not in JOBS:
			return None
		return JOBS[self.task_name].parse_result(self.return_value)
