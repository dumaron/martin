import math
from collections.abc import Callable
from dataclasses import dataclass

from django.core.exceptions import ValidationError

type Content = dict[str, str | float]
type Response = dict[str, float]

EARTH_RADIUS_KM = 6371
LOCATION_TOLERANCE_KM = 100


@dataclass(frozen=True)
class Evaluation:
	correct: bool
	response: Response


def distance_km(latitude_1: float, longitude_1: float, latitude_2: float, longitude_2: float) -> float:
	phi_1, lambda_1, phi_2, lambda_2 = map(math.radians, (latitude_1, longitude_1, latitude_2, longitude_2))
	haversine = (
		math.sin((phi_2 - phi_1) / 2) ** 2
		+ math.cos(phi_1) * math.cos(phi_2) * math.sin((lambda_2 - lambda_1) / 2) ** 2
	)
	return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(haversine))


def _is_number(value) -> bool:
	return isinstance(value, int | float) and not isinstance(value, bool)


@dataclass(frozen=True)
class FlashcardKind:
	name: str
	label: str
	text_fields: tuple[str, ...]
	number_fields: tuple[str, ...] = ()
	evaluate: Callable[[Content, Response], Evaluation] | None = None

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


def _evaluate_location(content: Content, response: Response) -> Evaluation:
	distance = distance_km(
		content['latitude'], content['longitude'], response['latitude'], response['longitude']
	)
	return Evaluation(
		correct=distance <= LOCATION_TOLERANCE_KM, response={**response, 'distance_km': round(distance, 1)}
	)


TEXT = FlashcardKind(name='text', label='Question and answer', text_fields=('question', 'answer'))
LOCATION = FlashcardKind(
	name='location',
	label='Location on a map',
	text_fields=('place',),
	number_fields=('latitude', 'longitude'),
	evaluate=_evaluate_location,
)

KINDS = {kind.name: kind for kind in (TEXT, LOCATION)}
