from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import IO, Annotated
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from django.core.files.base import ContentFile
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

from core.models import FlashcardGenerator
from core.models.flashcard_kind import KINDS
from core.utils.fp import concat, lfilter, lmap, lunique

DECK_FILE_NAME = 'deck.json'
IMAGE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp', '.gif')

Key = Annotated[str, StringConstraints(pattern=r'^[a-z0-9]+(-[a-z0-9]+)*$', max_length=100)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Subject = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
Predicate = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]

type FactTriple = tuple[str, str, str]


class DeckFileError(ValueError):
	def __init__(self, messages: list[str]):
		super().__init__('; '.join(messages))
		self.messages = messages


def _check_unique(label: str, values: Iterable[str]) -> None:
	values = list(values)
	repeated = sorted(set(filter(lambda value: values.count(value) > 1, values)))
	if repeated:
		raise ValueError(f'{label} used more than once: {", ".join(repeated)}')


class DeckFilePart(BaseModel):
	model_config = ConfigDict(extra='forbid')


class LocationContent(DeckFilePart):
	latitude: float = Field(ge=-90, le=90)
	longitude: float = Field(ge=-180, le=180)


class CardContent(DeckFilePart):
	text: Text
	image: Text | None = None
	location: LocationContent | None = None
	facts: list[tuple[Subject, Predicate, Text]] = []


class LessonContent(DeckFilePart):
	key: Key
	title: Name
	cards: list[CardContent] = Field(min_length=1)

	def facts(self) -> list[FactTriple]:
		return list(concat(map(lambda card: card.facts, self.cards)))

	def images(self) -> list[str]:
		return lfilter(None, map(lambda card: card.image, self.cards))


class GeneratorContent(DeckFilePart):
	name: Name
	kind: str
	query: Text
	templates: dict[str, Text]

	@model_validator(mode='after')
	def check_templates(self):
		if self.kind not in KINDS:
			raise ValueError(f'unknown kind "{self.kind}", use one of: {", ".join(KINDS)}')

		fields = KINDS[self.kind].fields
		if set(self.templates) != set(fields):
			raise ValueError(f'a {self.kind} generator needs exactly these templates: {", ".join(fields)}')

		errors = FlashcardGenerator(**self.model_dump()).template_errors()
		if errors:
			raise ValueError('; '.join(map(lambda error: f'{error[0]}: {error[1]}', errors.items())))
		return self


class DeckContent(DeckFilePart):
	key: Key
	name: Name
	generators: list[GeneratorContent] = []
	lessons: list[LessonContent] = Field(min_length=1)

	@model_validator(mode='after')
	def check_names(self):
		_check_unique('lesson key', map(lambda lesson: lesson.key, self.lessons))
		_check_unique('generator name', map(lambda generator: generator.name, self.generators))
		return self


@dataclass(frozen=True)
class DeckFile:
	content: DeckContent
	archive: ZipFile
	folder: PurePosixPath

	def image_path(self, image: str) -> str:
		return str(self.folder / image)

	def read_image(self, image: str) -> ContentFile:
		return ContentFile(self.archive.read(self.image_path(image)), name=PurePosixPath(image).name)

	def image_errors(self) -> list[str]:
		"""
		Describe the images named by the cards that are missing from the zip or are of an unsupported type.
		"""
		files = set(self.archive.namelist())

		def problem(image: str) -> str | None:
			if PurePosixPath(image).suffix.lower() not in IMAGE_EXTENSIONS:
				return f'{image} is not one of the supported images: {", ".join(IMAGE_EXTENSIONS)}'
			return None if self.image_path(image) in files else f'{image} is not in the zip'

		images = lunique(concat(map(lambda lesson: lesson.images(), self.content.lessons)))
		return lfilter(None, map(problem, images))


def _describe(error) -> str:
	place = ''.join(map(lambda part: f'[{part}]' if isinstance(part, int) else f'.{part}', error['loc']))
	message = error['msg'].removeprefix('Value error, ')
	return f'{place.lstrip(".")}: {message}' if place else message


def _open_archive(file: IO[bytes]) -> ZipFile:
	try:
		archive = ZipFile(file)
		broken = archive.testzip()
	except (BadZipFile, RuntimeError, ZlibError) as error:
		raise DeckFileError(['This is not a zip file that can be read']) from error
	if broken:
		raise DeckFileError([f'{broken} is damaged'])
	return archive


def read_deck_file(file: IO[bytes]) -> DeckFile:
	"""
	Read a deck from a zip holding a `deck.json` and the images its cards use.
	Raises a DeckFileError that lists everything wrong with it.
	"""
	archive = _open_archive(file)
	deck_paths = lfilter(lambda name: PurePosixPath(name).name == DECK_FILE_NAME, archive.namelist())
	if len(deck_paths) != 1:
		raise DeckFileError([f'The zip must hold one {DECK_FILE_NAME}, this one has {len(deck_paths)}'])

	try:
		content = DeckContent.model_validate_json(archive.read(deck_paths[0]))
	except ValidationError as error:
		raise DeckFileError(lmap(_describe, error.errors())) from error

	deck_file = DeckFile(content=content, archive=archive, folder=PurePosixPath(deck_paths[0]).parent)
	image_errors = deck_file.image_errors()
	if image_errors:
		raise DeckFileError(image_errors)
	return deck_file
