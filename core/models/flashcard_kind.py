from dataclasses import dataclass

from django.core.exceptions import ValidationError

type Content = dict[str, str | float]


def _is_number(value) -> bool:
	return isinstance(value, int | float) and not isinstance(value, bool)


@dataclass(frozen=True)
class FlashcardKind:
	name: str
	label: str
	text_fields: tuple[str, ...]
	number_fields: tuple[str, ...] = ()

	@property
	def fields(self) -> tuple[str, ...]:
		return self.text_fields + self.number_fields

	def clean(self, content: Content) -> None:
		if not isinstance(content, dict) or set(content) != set(self.fields):
			raise ValidationError(f'A {self.name} flashcard holds exactly: {", ".join(self.fields)}')
		if not all(map(lambda field: isinstance(content[field], str), self.text_fields)):
			raise ValidationError(f'{", ".join(self.text_fields)} of a {self.name} flashcard must be text')
		if not all(map(lambda field: _is_number(content[field]), self.number_fields)):
			raise ValidationError(f'{", ".join(self.number_fields)} of a {self.name} flashcard must be numbers')

	def identity(self, content: Content) -> tuple[str | float, ...]:
		return self.name, *map(content.__getitem__, self.fields)

	def title(self, content: Content) -> str:
		return content[self.text_fields[0]]


TEXT = FlashcardKind(name='text', label='Question and answer', text_fields=('question', 'answer'))
LOCATION = FlashcardKind(
	name='location',
	label='Location on a map',
	text_fields=('place',),
	number_fields=('latitude', 'longitude'),
)

KINDS = {kind.name: kind for kind in (TEXT, LOCATION)}
