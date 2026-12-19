import logging
import time
from traceback import format_exc

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.tasks import TaskContext, TaskResultStatus
from django.utils import timezone
from django.utils.json import normalize_json
from django.utils.module_loading import import_string

from apps.jobs.backend import to_task_result
from apps.jobs.job import JobLogger
from core.models import JobExecution

logger = logging.getLogger(__name__)


def fail_interrupted_executions() -> None:
	JobExecution.objects.filter(status=TaskResultStatus.RUNNING).update(
		status=TaskResultStatus.FAILED,
		finished_at=timezone.now(),
		traceback='Interrupted: the job runner stopped while the job was running',
	)


def claim_next_execution() -> JobExecution | None:
	execution = JobExecution.objects.filter(status=TaskResultStatus.READY).order_by('enqueued_at').first()
	if execution is None:
		return None

	claimed = JobExecution.objects.filter(pk=execution.pk, status=TaskResultStatus.READY).update(
		status=TaskResultStatus.RUNNING, started_at=timezone.now()
	)
	if not claimed:
		return None
	execution.refresh_from_db()
	return execution


def run(execution: JobExecution) -> None:
	try:
		task = import_string(execution.job_path)
		args = execution.args
		if task.takes_context:
			args = [TaskContext(task_result=to_task_result(task, execution, task.backend)), *args]
		return_value = task.call(*args, **execution.kwargs)
		execution.return_value = normalize_json(return_value)
		execution.status = TaskResultStatus.SUCCESSFUL
	except Exception as error:
		logger.exception('Job %s (execution %s) failed', execution.job_path, execution.id)
		JobLogger(execution.id, execution.job_name).error(f'Failed with {type(error).__name__}: {error}')
		execution.status = TaskResultStatus.FAILED
		execution.traceback = format_exc()

	execution.finished_at = timezone.now()
	execution.save()


class Command(BaseCommand):
	help = 'Execute the enqueued jobs one at a time, as long as it runs'

	def handle(self, *args, **options):
		fail_interrupted_executions()
		self.stdout.write('Job runner started')

		while True:
			close_old_connections()
			execution = claim_next_execution()
			if execution is None:
				time.sleep(1)
				continue

			run(execution)
			self.stdout.write(f'{execution.job_name} #{execution.id}: {execution.get_status_display()}')
