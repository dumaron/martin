from dataclasses import dataclass
from typing import Any

from django.tasks import Task
from pydantic import BaseModel, ConfigDict, JsonValue, TypeAdapter


class JobResult(BaseModel):
	model_config = ConfigDict(frozen=True)

	version: int


@dataclass(frozen=True)
class Job:
	task: Task
	result_type: Any

	@property
	def name(self) -> str:
		return self.task.name

	def parse_result(self, return_value: JsonValue) -> JobResult:
		return TypeAdapter(self.result_type).validate_python(return_value)
