from abc import ABC, abstractmethod
from typing import ClassVar

from django.core.exceptions import ValidationError

from core.utils.fp import lfilter

type Content = dict[str, str | float]


def _is_a(value, field_type: type) -> bool:
	if field_type is float:
		return isinstance(value, int | float) and not isinstance(value, bool)
	return isinstance(value, field_type)


class FlashcardKind(ABC):
	name: ClassVar[str]
	label: ClassVar[str]
	fields: ClassVar[dict[str, type]]

	@abstractmethod
	def title(self, content: Content) -> str: ...

	def clean(self, content: Content) -> None:
		if not isinstance(content, dict) or set(content) != set(self.fields):
			raise ValidationError(f'A {self.name} flashcard holds exactly: {", ".join(self.fields)}')
		wrong = lfilter(lambda field: not _is_a(content[field], self.fields[field]), self.fields)
		if wrong:
			raise ValidationError(f'Wrong type in a {self.name} flashcard: {", ".join(wrong)}')

	def parse(self, values: dict[str, str]) -> Content | None:
		try:
			content = {field: field_type(values[field]) for field, field_type in self.fields.items()}
			self.clean(content)
		except ValueError, ValidationError:
			return None
		return content

	@abstractmethod
	def structure(self, content: Content) -> str: ...


class TextKind(FlashcardKind):
	name = 'text'
	label = 'Question and answer'
	fields = {'question': str, 'answer': str}

	def title(self, content: Content) -> str:
		return content['question']

	def structure(self, content: Content) -> str:
		return f'text({content["question"]!r}, {content["answer"]!r})'


class LocationKind(FlashcardKind):
	name = 'location'
	label = 'Location on a map'
	fields = {'place': str, 'latitude': float, 'longitude': float}

	def title(self, content: Content) -> str:
		return content['place']

	def clean(self, content: Content) -> None:
		super().clean(content)
		if not -90 <= content['latitude'] <= 90 or not -180 <= content['longitude'] <= 180:
			raise ValidationError(
				'A location needs a latitude between -90 and 90 and a longitude between -180 and 180'
			)

	def structure(self, content: Content) -> str:
		return f'location({content["place"]!r}, {content["latitude"]}, {content["longitude"]})'


TEXT = TextKind()
LOCATION = LocationKind()

KINDS = {kind.name: kind for kind in (TEXT, LOCATION)}
