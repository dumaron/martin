from django import forms
from django.shortcuts import redirect, render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.decks import DeckFileError, known_facts, read_deck_file, review_deck
from core.models import FlashcardGenerator
from core.mutations import import_deck


class DeckImportForm(forms.Form):
	deck_file = forms.FileField(label='Deck', widget=forms.FileInput(attrs={'accept': '.zip'}))

	def clean_deck_file(self):
		try:
			return read_deck_file(self.cleaned_data['deck_file'])
		except DeckFileError as error:
			raise forms.ValidationError(error.messages) from error


page = Page(name='deck_import_page', base_route='knowledge/decks/import')


def _render(request, form):
	facts = known_facts()
	return render(
		request,
		'deck_import/deck_import.html',
		{
			'form': form,
			'entities': sorted(set(map(lambda fact: fact[0], facts))),
			'predicates': sorted(set(map(lambda fact: fact[1], facts))),
			'generators': FlashcardGenerator.objects.order_by('name'),
			'page_header': page_header(
				'Import deck', links=[connected('List', 'All decks', 'deck_list_page.main_render')]
			),
		},
	)


@page.main
def main_render(request):
	return _render(request, DeckImportForm())


@page.action('preview')
def preview_deck(request):
	form = DeckImportForm(request.POST, request.FILES)
	review = review_deck(form.cleaned_data['deck_file'].content) if form.is_valid() else None
	return render(request, 'deck_import/partial_deck_preview.html', {'form': form, 'review': review})


@page.action('import')
def import_deck_file(request):
	form = DeckImportForm(request.POST, request.FILES)
	if form.is_valid():
		import_deck(form.cleaned_data['deck_file'])
		return redirect('deck_list_page.main_render')
	else:
		return _render(request, form)
