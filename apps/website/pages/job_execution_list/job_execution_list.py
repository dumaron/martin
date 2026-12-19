import django_tables2 as tables
from django.shortcuts import render

from apps.website.components.page_header import page_header
from apps.website.pages.page import Page
from core.models import JobExecution


class JobExecutionTable(tables.Table):
	job_name = tables.LinkColumn(
		'job_execution_detail_page.main_render',
		args=[tables.A('pk')],
		accessor='job_name',
		orderable=False,
		verbose_name='Job',
	)
	status = tables.Column(verbose_name='Status')
	enqueued_at = tables.DateTimeColumn(verbose_name='Enqueued at', format='Y-m-d H:i:s')
	started_at = tables.DateTimeColumn(verbose_name='Started at', format='Y-m-d H:i:s')
	duration = tables.Column(empty_values=(), orderable=False, verbose_name='Duration')

	class Meta:
		model = JobExecution
		template_name = 'django_tables2/table.html'
		fields = ('job_name', 'status', 'enqueued_at', 'started_at', 'duration')

	def render_duration(self, record):
		if record.duration_seconds is None:
			return '-'
		return f'{record.duration_seconds:.2f}s'


page = Page(name='job_execution_list_page', base_route='jobs/executions')


@page.main
def main_render(request):
	table = JobExecutionTable(JobExecution.objects.order_by('-enqueued_at'))
	tables.RequestConfig(request).configure(table)
	return render(
		request,
		'job_execution_list/job_execution_list.html',
		{'table': table, 'page_header': page_header('Job executions')},
	)
