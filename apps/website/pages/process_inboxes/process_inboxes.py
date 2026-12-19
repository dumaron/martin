from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import Inbox, Project

page = Page(name='process_inboxes_page', base_route='flows/process-inboxes')


@page.main
def main_render(request):
	# TODO add description
	# Get the oldest unprocessed inbox item
	oldest_inbox = Inbox.objects.filter(processed_at__isnull=True).order_by('created_at').first()
	projects = Project.objects.filter(status='active')

	return render(
		request,
		'process_inboxes/process_inboxes.html',
		{
			'inbox': oldest_inbox,
			'projects': projects,
			'page_header': page_header(
				'Processing inbox',
				links=[
					connected('List', 'Project work tree', 'project_work_tree_page.main_render'),
					connected('Create', 'Capture inbox item', 'capture_inbox_page.main_render'),
				],
			),
		},
	)


@page.action('process-inbox')
def process_inbox(request):
	# TODO write description for process_inbox_item action

	inbox_id = request.POST.get('inbox_id', '')
	if not inbox_id.isdecimal():
		return HttpResponseBadRequest('Invalid inbox id')

	inbox = get_object_or_404(Inbox, pk=int(inbox_id))
	inbox.processed_at = timezone.now()
	inbox.save()

	return redirect('process_inboxes_page.main_render')
