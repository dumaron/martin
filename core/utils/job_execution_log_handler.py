import logging
from contextvars import ContextVar

from django.db import DatabaseError
from django.dispatch import receiver
from django.tasks.signals import task_finished, task_started

current_execution_id: ContextVar[str | None] = ContextVar('current_execution_id', default=None)


@receiver(task_started)
def set_current_execution(task_result, **kwargs):
	current_execution_id.set(task_result.id)


@receiver(task_finished)
def clear_current_execution(**kwargs):
	current_execution_id.set(None)


class JobExecutionLogHandler(logging.Handler):
	def emit(self, record: logging.LogRecord) -> None:
		execution_id = current_execution_id.get()
		if execution_id is None:
			return

		from core.models import JobExecutionLog

		try:
			JobExecutionLog.objects.create(
				execution_id=execution_id, level=record.levelno, message=self.format(record)
			)
		except DatabaseError:
			self.handleError(record)
