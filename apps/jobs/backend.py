from django.tasks import Task, TaskResult
from django.tasks.backends.base import BaseTaskBackend
from django.utils.json import normalize_json

from core.models import JobExecution


def to_task_result(task: Task, execution: JobExecution, backend: str) -> TaskResult:
	return TaskResult(
		task=task,
		id=str(execution.id),
		status=execution.status,
		enqueued_at=execution.enqueued_at,
		started_at=execution.started_at,
		finished_at=execution.finished_at,
		last_attempted_at=execution.started_at,
		args=execution.args,
		kwargs=execution.kwargs,
		backend=backend,
		errors=[],
		worker_ids=[],
	)


class JobBackend(BaseTaskBackend):
	def enqueue(self, task, args, kwargs):
		self.validate_task(task)
		execution = JobExecution.objects.create(
			job_path=task.module_path, args=normalize_json(args), kwargs=normalize_json(kwargs)
		)
		return to_task_result(task, execution, self.alias)
