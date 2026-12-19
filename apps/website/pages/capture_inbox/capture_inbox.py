from django import forms
from django.shortcuts import render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import Inbox


class InboxForm(forms.ModelForm):
	class Meta:
		model = Inbox
		fields = ['content']
		widgets = {'content': forms.Textarea(attrs={'rows': 4, 'placeholder': ''})}


def _header():
	return page_header(
		'Capture inbox item',
		links=[connected('Workflow', 'Empty inbox', 'process_inboxes_page.main_render')],
	)


page = Page(name='capture_inbox_page', base_route='pages/create-inbox-item')


@page.main
def main_render(request):
	form = InboxForm()
	return render(
		request,
		'capture_inbox/capture_inbox.html',
		{'form': form, 'creation_success': False, 'page_header': _header()},
	)


@page.action('create')
def capture_inbox_item(request):
	form = InboxForm(request.POST)
	if form.is_valid():
		form.save()
		# Redirect to the main render to show the success state
		return render(
			request,
			'capture_inbox/capture_inbox.html',
			{'form': InboxForm(), 'creation_success': True, 'page_header': _header()},
		)
	return render(
		request,
		'capture_inbox/capture_inbox.html',
		{'form': form, 'creation_success': False, 'page_header': _header()},
	)
