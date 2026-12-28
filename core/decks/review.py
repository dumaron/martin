from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from core.decks.deck_file import CardContent, DeckContent, FactTriple
from core.hkm.hkmq import parse
from core.hkm.models import CurrentFact, PredicateRule
from core.models import Deck, FlashcardGenerator, LessonCard
from core.utils.fp import concat, lfilter, lmap, lunique

COORDINATE_LIMITS = {'latitude': 90, 'longitude': 180}


@dataclass(frozen=True)
class LessonReview:
	title: str
	card_count: int
	fact_count: int
	status: str


@dataclass(frozen=True)
class GeneratorReview:
	name: str
	status: str


@dataclass(frozen=True)
class DeckReview:
	name: str
	deck: Deck | None
	lessons: list[LessonReview]
	generators: list[GeneratorReview]
	fact_count: int
	known_count: int
	new_predicates: list[str]
	used_predicates: list[str]
	unasked_predicates: list[str]
	added_values: list[tuple[FactTriple, list[str]]]
	shared_names: list[tuple[str, str, list[str]]]
	coordinate_problems: list[str]


def known_facts(other_than: Deck | None = None) -> set[FactTriple]:
	"""
	The facts of the knowledge base, plus those waiting in the lessons still to do of every deck, or of every
	deck but one.
	"""
	waiting = LessonCard.objects.filter(lesson__completed_at=None).exclude(lesson__deck=other_than)
	return {
		*CurrentFact.objects.values_list('subject', 'predicate', 'object'),
		*map(tuple, concat(waiting.values_list('facts', flat=True))),
	}


def predicates_of(facts: Iterable[FactTriple]) -> set[str]:
	return set(map(lambda fact: fact[1], facts))


def _asked_predicates(queries: Iterable[str]) -> set[str]:
	asked = set(map(lambda row: row.predicate, concat(map(parse, queries))))
	rules = PredicateRule.objects.filter(implied_predicate__in=asked)
	return asked | set(rules.values_list('source_predicate', flat=True))


def _added_values(facts: list[FactTriple], known: set[FactTriple]) -> list[tuple[FactTriple, list[str]]]:
	values = defaultdict(set)
	for subject, predicate, value in known:
		values[subject, predicate].add(value)

	added = filter(lambda fact: values.get(fact[:2]) and fact[2] not in values[fact[:2]], facts)
	return lmap(lambda fact: (fact, sorted(values[fact[:2]])), added)


def _shared_names(facts: list[FactTriple], known: set[FactTriple]) -> list[tuple[str, str, list[str]]]:
	entities = defaultdict(set)
	for subject, predicate, value in {*known, *facts}:
		if predicate == 'name':
			entities[value.casefold()].add(subject)

	names = filter(lambda fact: fact[1] == 'name', facts)
	others = map(lambda fact: (fact[0], fact[2], sorted(entities[fact[2].casefold()] - {fact[0]})), names)
	return lfilter(lambda shared: shared[2], others)


def _coordinate(text: str) -> float | None:
	try:
		return float(text)
	except ValueError:
		return None


def _coordinate_problems(card: CardContent) -> list[str]:
	def problem(fact: FactTriple) -> str | None:
		subject, predicate, value = fact
		coordinate = _coordinate(value)
		if coordinate is None or not abs(coordinate) <= COORDINATE_LIMITS[predicate]:
			return f'{subject}: "{value}" is not a valid {predicate}'

		shown = getattr(card.location, predicate, coordinate)
		if shown != coordinate:
			return f'{subject}: the {predicate} is {value}, but the map of the card shows {shown}'
		return None

	coordinates = filter(lambda fact: fact[1] in COORDINATE_LIMITS, card.facts)
	return lfilter(None, map(problem, coordinates))


def review_deck(content: DeckContent) -> DeckReview:
	"""
	Preview what importing a deck would do, and point out what is worth a second look before doing it.
	"""
	deck = Deck.objects.filter(key=content.key).first()
	lessons = {lesson.key: lesson for lesson in deck.lessons.all()} if deck else {}
	generators = set(deck.generators.values_list('name', flat=True)) if deck else set()

	def lesson_status(key: str) -> str:
		if key not in lessons:
			return 'new'
		return 'completed' if lessons[key].completed_at else 'replaced'

	def is_removed(lesson) -> bool:
		return lesson.key not in kept_lessons and not lesson.completed_at

	kept_lessons = set(map(lambda lesson: lesson.key, content.lessons))
	kept_generators = set(map(lambda generator: generator.name, content.generators))
	incoming = lfilter(lambda lesson: lesson_status(lesson.key) != 'completed', content.lessons)
	facts = lunique(concat(map(lambda lesson: lesson.facts(), incoming)))
	known = known_facts(other_than=deck)
	used_predicates = predicates_of(known_facts())
	other_generators = FlashcardGenerator.objects.exclude(deck=deck) if deck else FlashcardGenerator.objects
	queries = [
		*other_generators.values_list('query', flat=True),
		*map(lambda generator: generator.query, content.generators),
	]

	return DeckReview(
		name=content.name,
		deck=deck,
		lessons=[
			*map(
				lambda lesson: LessonReview(
					lesson.title, len(lesson.cards), len(lesson.facts()), lesson_status(lesson.key)
				),
				content.lessons,
			),
			*map(lambda lesson: LessonReview(lesson.title, 0, 0, 'removed'), filter(is_removed, lessons.values())),
		],
		generators=[
			*map(
				lambda generator: GeneratorReview(generator.name, 'replaced' if generator.name in generators else 'new'),
				content.generators,
			),
			*map(lambda name: GeneratorReview(name, 'removed'), sorted(generators - kept_generators)),
		],
		fact_count=len(facts),
		known_count=len(known & set(facts)),
		new_predicates=sorted(predicates_of(facts) - used_predicates),
		used_predicates=sorted(used_predicates),
		unasked_predicates=sorted(predicates_of(facts) - _asked_predicates(queries)),
		added_values=_added_values(facts, known),
		shared_names=_shared_names(facts, known),
		coordinate_problems=lunique(
			concat(map(_coordinate_problems, concat(map(lambda lesson: lesson.cards, incoming))))
		),
	)
