from dataclasses import dataclass

from django.db.models import Prefetch
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from toolz import groupby

from apps.website.components.quick_links import quick_link
from apps.website.pages.page import Page
from core.models import Project, Task
from core.utils.fp import lmap

page = Page(name='project_work_tree_page', base_route='pages/project-work-tree')


@dataclass(frozen=True)
class ProjectNode:
	project: Project
	active_tasks: list[Task]
	children: list[ProjectNode]


def active_project_tree() -> list[ProjectNode]:
	projects = Project.objects.filter(status='active').prefetch_related(
		Prefetch(
			'tasks', queryset=Task.objects.filter(status__in=['active', 'pending']), to_attr='prefetched_active_tasks'
		)
	)
	projects_by_parent_id = groupby(lambda project: project.parent_id, projects)

	def node(project: Project) -> ProjectNode:
		return ProjectNode(
			project=project,
			active_tasks=project.prefetched_active_tasks,
			children=lmap(node, projects_by_parent_id.get(project.id, [])),
		)

	return lmap(node, projects_by_parent_id.get(None, []))


@page.main
def main_render(request):
	orphan_tasks = Task.objects.filter(project__isnull=True, status__in=['pending', 'active'])

	return render(
		request,
		'project_work_tree/project_work_tree.html',
		{'root_nodes': active_project_tree(), 'orphan_tasks': orphan_tasks},
	)


@page.partial('add-orphan-task-form')
def add_orphan_task_form(request):
	return render(request, 'project_work_tree/add_orphan_task_form.html')


@page.action('create-orphan-task')
def create_orphan_task(request):
	description = request.POST.get('description', '').strip()

	if not description:
		return HttpResponseBadRequest('A task needs a description')

	task = Task.objects.create(description=description, status='pending')
	return render(request, 'project_work_tree/task_item.html', {'task': task})


@page.partial('<int:project_id>/add-task-form')
def add_project_task_form(request, project_id):
	project = get_object_or_404(Project, pk=project_id)
	return render(request, 'project_work_tree/add_task_form.html', {'project': project})


@page.action('<int:project_id>/create-task')
def create_project_task(request, project_id):
	project = get_object_or_404(Project, pk=project_id)
	description = request.POST.get('description', '').strip()

	if not description:
		return HttpResponseBadRequest('A task needs a description')

	task = Task.objects.create(project=project, description=description, status='pending')
	return render(request, 'project_work_tree/task_item.html', {'task': task})


@page.partial('<int:project_id>/add-subproject-form')
def add_subproject_form(request, project_id):
	project = get_object_or_404(Project, pk=project_id)
	return render(request, 'project_work_tree/add_subproject_form.html', {'project': project})


@page.action('<int:project_id>/create-subproject')
def create_subproject(request, project_id):
	parent_project = get_object_or_404(Project, pk=project_id)
	title = request.POST.get('title', '').strip()

	if not title:
		return HttpResponseBadRequest('A project needs a title')

	subproject = Project.objects.create(title=title, parent=parent_project, status='active')
	return render(
		request,
		'project_work_tree/subproject_item.html',
		{'subproject_node': ProjectNode(project=subproject, active_tasks=[], children=[])},
	)


@page.partial('project/<int:project_id>/detail')
def project_detail(request, project_id):
	project = get_object_or_404(Project, pk=project_id)
	return render(
		request,
		'project_work_tree/project_detail.html',
		{
			'project': project,
			'updates': project.updates.all(),
			'status_choices': Project.STATUS_CHOICES,
			'quick_links': [
				quick_link('Open full project page', 'project_detail_page.main_render', project.id),
			],
		},
	)


@page.action('project/<int:project_id>/save-notes')
def save_project_notes(request, project_id):
	project = get_object_or_404(Project, pk=project_id)
	project.save_notes(request.POST.get('notes', ''))

	return render(request, 'project_work_tree/partial_project_notes.html', {'project': project})


@page.action('project/<int:project_id>/create-update')
def create_project_update(request, project_id):
	project = get_object_or_404(Project, pk=project_id)
	content = request.POST.get('content', '').strip()

	if not content:
		return HttpResponseBadRequest('A project update needs some content')

	project.add_update(content)

	return render(
		request,
		'project_work_tree/partial_project_updates.html',
		{'project': project, 'updates': project.updates.all()},
	)


@page.action('project/<int:project_id>/update-status')
def update_project_status(request, project_id):
	project = get_object_or_404(Project, pk=project_id)
	new_status = request.POST.get('status', '').strip()

	if new_status not in dict(Project.STATUS_CHOICES):
		return HttpResponseBadRequest('Invalid project status')

	project.status = new_status
	project.save()

	return redirect('project_work_tree_page.main_render')


@page.partial('task/<int:task_id>/detail')
def task_detail(request, task_id):
	task = get_object_or_404(Task, pk=task_id)
	return render(request, 'project_work_tree/task_detail.html', {'task': task})


@page.action('task/<int:task_id>/update-status')
def update_task_status(request, task_id):
	task = get_object_or_404(Task, pk=task_id)
	new_status = request.POST.get('status', '').strip()

	if new_status not in dict(Task.STATUS_CHOICES):
		return HttpResponseBadRequest('Invalid task status')

	status_handlers = {'completed': lambda t: t.mark_as_completed(), 'aborted': lambda t: t.abort()}

	handler = status_handlers.get(new_status)
	if handler:
		handler(task)
	else:
		task.status = new_status
		task.save()

	return redirect('project_work_tree_page.main_render')


@page.action('mark-tasks-complete')
def mark_tasks_complete(request):
	task_ids = request.POST.getlist('task_ids')

	if task_ids:
		Task.objects.filter(id__in=task_ids).update(status='completed', completed_at=timezone.now())

	return redirect('project_work_tree_page.main_render')
