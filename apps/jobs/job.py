from dataclasses import dataclass
from typing import Any

from django.tasks import Task, task
from pydantic import BaseModel, ConfigDict, JsonValue, TypeAdapter

from core.models import JobExecutionLog


class JobResult(BaseModel):
	model_config = ConfigDict(frozen=True)

	version: int


class JobLogger:
	def __init__(self, execution_id: int):
		self.execution_id = execution_id

	def info(self, message: str) -> None:
		self._write(JobExecutionLog.Level.INFO, message)

	def warning(self, message: str) -> None:
		self._write(JobExecutionLog.Level.WARNING, message)

	def error(self, message: str) -> None:
		self._write(JobExecutionLog.Level.ERROR, message)

	def _write(self, level: JobExecutionLog.Level, message: str) -> None:
		JobExecutionLog.objects.create(execution_id=self.execution_id, level=level, message=message)


def job(func) -> Task:
	def run(context, *args, **kwargs):
		return func(JobLogger(int(context.task_result.id)), *args, **kwargs)

	run.__module__ = func.__module__
	run.__name__ = func.__name__
	run.__qualname__ = func.__qualname__
	return task(run, takes_context=True)


@dataclass(frozen=True)
class Job:
	task: Task
	result_type: Any

	@property
	def name(self) -> str:
		return self.task.name

	def parse_result(self, return_value: JsonValue) -> JobResult:
		return TypeAdapter(self.result_type).validate_python(return_value)
