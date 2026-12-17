import logging
from contextvars import ContextVar

from django.db import DatabaseError

current_execution_id: ContextVar[int | None] = ContextVar('current_execution_id', default=None)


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
