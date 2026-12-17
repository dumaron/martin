from django.tasks import TaskResult
from django.tasks.backends.base import BaseTaskBackend
from django.utils.json import normalize_json


class JobBackend(BaseTaskBackend):
	def enqueue(self, task, args, kwargs):
		from core.models import JobExecution

		self.validate_task(task)
		execution = JobExecution.objects.create(
			job_path=task.module_path, args=normalize_json(args), kwargs=normalize_json(kwargs)
		)
		return TaskResult(
			task=task,
			id=str(execution.id),
			status=execution.status,
			enqueued_at=execution.enqueued_at,
			started_at=None,
			finished_at=None,
			last_attempted_at=None,
			args=execution.args,
			kwargs=execution.kwargs,
			backend=self.alias,
			errors=[],
			worker_ids=[],
		)
