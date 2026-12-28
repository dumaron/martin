from django import forms
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from core.models import Flashcard
from core.models.flashcard_kind import KINDS, LOCATION, TEXT, FlashcardKind
from core.utils.fp import first


class FlashcardForm(forms.ModelForm):
	kind: FlashcardKind

	class Meta:
		model = Flashcard
		fields = ['tags']

	def __init__(self, *args, **kwargs):
		super().__init__(*args, **kwargs)
		self.fields['tags'].required = False
		if self.instance.pk:
			self.initial.update(self.instance.content)

	def clean(self):
		cleaned_data = super().clean()
		if not self.errors:
			self.instance.kind = self.kind.name
			self.instance.content = {field: cleaned_data[field] for field in self.kind.fields}
			twin = self.instance.structurally_identical().first()
			if twin:
				self.add_error(
					first(list(self.kind.fields)), f'Flashcard #{twin.id} is structurally identical to this one'
				)
		return cleaned_data


class TextFlashcardForm(FlashcardForm):
	kind = TEXT
	question = forms.CharField(widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Question'}))
	answer = forms.CharField(widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Answer'}))


class LocationFlashcardForm(FlashcardForm):
	kind = LOCATION
	place = forms.CharField(widget=forms.TextInput(attrs={'placeholder': 'Genoa'}))
	latitude = forms.FloatField(
		min_value=-90, max_value=90, widget=forms.NumberInput(attrs={'placeholder': 'Latitude'})
	)
	longitude = forms.FloatField(
		min_value=-180, max_value=180, widget=forms.NumberInput(attrs={'placeholder': 'Longitude'})
	)


FORMS = {form.kind.name: form for form in (TextFlashcardForm, LocationFlashcardForm)}


def _header(flashcard):
	if flashcard and flashcard.generated_at:
		title = 'Flashcard'
	elif flashcard:
		title = 'Edit flashcard'
	else:
		title = 'Add flashcard'

	return page_header(title, links=[connected('List', 'All flashcards', 'flashcard_list_page.main_render')])


def _fields_template(kind):
	return f'flashcard_upsert/partial_{kind.name}_fields.html'


def _render(request, flashcard, form):
	return render(
		request,
		'flashcard_upsert/flashcard_upsert.html',
		{
			'flashcard': flashcard,
			'form': form,
			'kind': form.kind,
			'kinds': KINDS.values(),
			'fields_template': _fields_template(form.kind),
			'page_header': _header(flashcard),
		},
	)


page = Page(name='flashcard_upsert_page', base_route='knowledge/flashcards')


def _flashcard_or_none(flashcard_id):
	return get_object_or_404(Flashcard, pk=flashcard_id) if flashcard_id else None


@page.main(['new', '<int:flashcard_id>/edit'])
def main_render(request, flashcard_id=None):
	flashcard = _flashcard_or_none(flashcard_id)
	form_class = FORMS[flashcard.kind] if flashcard else TextFlashcardForm
	return _render(request, flashcard, form_class(instance=flashcard))


@page.partial('new/fields')
def kind_fields(request):
	kind = request.GET.get('kind')
	if kind not in FORMS:
		return HttpResponseBadRequest('Unknown flashcard kind')

	form = FORMS[kind]()
	return render(request, _fields_template(form.kind), {'form': form})


@page.action('<int?:flashcard_id>/save')
def save_flashcard(request, flashcard_id=None):
	flashcard = _flashcard_or_none(flashcard_id)
	if flashcard and flashcard.generated_at:
		return HttpResponseBadRequest('Generated flashcards cannot be edited')

	kind = flashcard.kind if flashcard else request.POST.get('kind')
	if kind not in FORMS:
		return HttpResponseBadRequest('Unknown flashcard kind')

	form = FORMS[kind](request.POST, instance=flashcard)
	if form.is_valid():
		form.save()
		return redirect('flashcard_list_page.main_render')
	else:
		return _render(request, flashcard, form)


@page.action('<int:flashcard_id>/delete')
def delete_flashcard(request, flashcard_id):
	flashcard = get_object_or_404(Flashcard, pk=flashcard_id)
	if flashcard.generated_at:
		return HttpResponseBadRequest('Generated flashcards cannot be deleted')
	flashcard.delete()
	return redirect('flashcard_list_page.main_render')
