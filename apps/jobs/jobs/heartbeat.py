from datetime import datetime
from typing import Literal

from django.utils import timezone

from apps.jobs.job import JobLogger, JobResult, job


class HeartbeatResultV1(JobResult):
	version: Literal[1] = 1
	alive_at: datetime


type HeartbeatResult = HeartbeatResultV1


@job
def heartbeat(log: JobLogger) -> dict:
	log.info('Martin is alive')
	return HeartbeatResultV1(alive_at=timezone.now()).model_dump(mode='json')
