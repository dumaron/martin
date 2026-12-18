from django.tasks import TaskResultStatus

from apps.jobs.job import Job, JobResult
from apps.jobs.jobs.heartbeat import HeartbeatResult, heartbeat
from core.models import JobExecution

JOBS: dict[str, Job] = {job.name: job for job in (Job(heartbeat, HeartbeatResult),)}


def parse_execution_result(execution: JobExecution) -> JobResult | None:
	if execution.status != TaskResultStatus.SUCCESSFUL or execution.job_name not in JOBS:
		return None
	return JOBS[execution.job_name].parse_result(execution.return_value)
