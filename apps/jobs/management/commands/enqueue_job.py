from django.core.management.base import BaseCommand

from apps.jobs.jobs import JOBS


class Command(BaseCommand):
	help = 'Enqueue a job: the job runner (`manage.py run_jobs`) will execute it'

	def add_arguments(self, parser):
		parser.add_argument('name', choices=sorted(JOBS), help='Name of the job to enqueue')

	def handle(self, *args, **options):
		execution = JOBS[options['name']].task.enqueue()
		self.stdout.write(f'Enqueued {options["name"]}: {execution.id}')
