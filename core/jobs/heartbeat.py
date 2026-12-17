import logging
from datetime import datetime
from typing import Literal

from django.tasks import task
from django.utils import timezone

from core.jobs.job import JobResult

logger = logging.getLogger(__name__)


class HeartbeatResultV1(JobResult):
	version: Literal[1] = 1
	alive_at: datetime


type HeartbeatResult = HeartbeatResultV1


@task
def heartbeat() -> dict:
	logger.info('Martin is alive')
	return HeartbeatResultV1(alive_at=timezone.now()).model_dump(mode='json')
