from core.jobs.heartbeat import HeartbeatResult, heartbeat
from core.jobs.job import Job, JobResult

JOBS: dict[str, Job] = {job.name: job for job in (Job(heartbeat, HeartbeatResult),)}

__all__ = ['JOBS', 'Job', 'JobResult']
