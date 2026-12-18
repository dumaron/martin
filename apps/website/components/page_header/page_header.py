from collections.abc import Sequence
from dataclasses import dataclass

from django.urls import reverse
from toolz import groupby

from core.utils.fp import lmap

ICONS = ('add', 'edit', 'upload')


@dataclass(frozen=True)
class HeaderLink:
	kind: str
	label: str
	url: str


@dataclass(frozen=True)
class HeaderLinkGroup:
	kind: str
	links: list[HeaderLink]


@dataclass(frozen=True)
class HeaderAction:
	label: str
	icon: str
	url: str


@dataclass(frozen=True)
class PageHeader:
	title: str
	groups: list[HeaderLinkGroup]
	actions: list[HeaderAction]


def connected(kind: str, label: str, url_name: str, /, *args, **kwargs) -> HeaderLink:
	return HeaderLink(kind=kind, label=label, url=reverse(url_name, args=args, kwargs=kwargs))


def action(label: str, icon: str, url_name: str, /, *args, **kwargs) -> HeaderAction:
	if icon not in ICONS:
		raise ValueError(f'Unknown page header icon {icon!r}, expected one of {ICONS}')

	return HeaderAction(label=label, icon=icon, url=reverse(url_name, args=args, kwargs=kwargs))


def page_header(
	title: str, links: Sequence[HeaderLink] = (), actions: Sequence[HeaderAction] = ()
) -> PageHeader:
	"""
	Build the header shown at the top of a page: its title, the pages connected to it grouped by kind, and its
	actions. The URLs are reversed by `connected` and `action`, so a typo in a route name fails while rendering
	the view instead of producing a dead link.

		page_header(
			f'Bank file import #{bank_file_import.id}',
			links=[connected('List', 'All bank imports', 'bank_file_import_list_page.main_render')],
			actions=[action('Import another file', 'upload', 'bank_export_import_page.main_render')],
		)
	"""
	links_by_kind = groupby(lambda link: link.kind, links)
	groups = lmap(lambda kind: HeaderLinkGroup(kind=kind, links=links_by_kind[kind]), links_by_kind)
	return PageHeader(title=title, groups=groups, actions=list(actions))
