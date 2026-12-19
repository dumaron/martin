import json

from django.shortcuts import get_object_or_404, render

from apps.jobs.jobs import parse_execution_result
from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import JobExecution

page = Page(name='job_execution_detail_page', base_route='jobs/executions/<int:execution_id>')


@page.main
def main_render(request, execution_id):
	execution = get_object_or_404(JobExecution, pk=execution_id)
	result = parse_execution_result(execution)
	result_templates = [
		f'job_execution_detail/partial_{execution.job_name}_result_v{result.version}.html' if result else None,
		'job_execution_detail/partial_raw_result.html',
	]

	return render(
		request,
		'job_execution_detail/job_execution_detail.html',
		{
			'execution': execution,
			'arguments': json.dumps({'args': execution.args, 'kwargs': execution.kwargs}, indent=2),
			'result': result,
			'raw_result': json.dumps(execution.return_value, indent=2),
			'result_templates': list(filter(None, result_templates)),
			'logs': execution.logs.all(),
			'page_header': page_header(
				f'Job execution #{execution.id}: {execution.job_name}',
				links=[connected('List', 'All job executions', 'job_execution_list_page.main_render')],
			),
		},
	)
