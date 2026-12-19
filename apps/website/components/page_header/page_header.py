from collections.abc import Sequence
from dataclasses import dataclass

from django.urls import reverse


@dataclass(frozen=True)
class HeaderLink:
	kind: str
	label: str
	url: str


@dataclass(frozen=True)
class PageHeader:
	title: str
	links: list[HeaderLink]


def connected(kind: str, label: str, url_name: str, /, *args, **kwargs) -> HeaderLink:
	return HeaderLink(kind=kind, label=label, url=reverse(url_name, args=args, kwargs=kwargs))


def page_header(title: str, links: Sequence[HeaderLink] = ()) -> PageHeader:
	"""
	Build the header shown at the top of a page: its title and the pages connected to it, each with its kind. The
	URLs are reversed by `connected`, so a typo in a route name fails while rendering the view instead of
	producing a dead link.

		page_header(
			f'Bank file import #{bank_file_import.id}',
			links=[
				connected('List', 'All bank imports', 'bank_file_import_list_page.main_render'),
				connected('Create', 'Import another file', 'bank_export_import_page.main_render'),
			],
		)
	"""
	return PageHeader(title=title, links=list(links))
