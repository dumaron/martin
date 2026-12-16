from toolz import concat, curry, juxt, pipe, pluck, unique
from toolz.curried import sorted

# `pipe`, `pluck`, `sorted`, `concat`, `unique` and `juxt` are re-exported as-is: toolz's versions already do exactly
# what we want, and keeping them here means callers get the whole fp toolbox from a single import instead of
# reaching into toolz.
__all__ = [
	'pipe',
	'pluck',
	'sorted',
	'concat',
	'unique',
	'juxt',
	'lmap',
	'lfilter',
	'lunique',
	'separate',
	'ternary',
	'eq',
	'either',
	'first',
	'first_or_none',
	'last',
	'key',
	'value',
]


@curry
def lmap(f, seq):
	"""Curried, data-last, non-lazy map for Python iterables.

	`lmap(f, seq)` returns a list immediately;
	`lmap(f)` returns a reusable function awaiting the sequence — handy for composing data-last pipelines.
	"""
	return list(map(f, seq))


@curry
def lfilter(pred, seq):
	"""Curried, data-last, non-lazy filter for Python iterables.

	`lfilter(pred, seq)` returns a list immediately;
	`lfilter(pred)` returns a reusable function awaiting the sequence — handy for composing data-last pipelines.
	"""
	return list(filter(pred, seq))


@curry
def separate(pred, seq):
	"""Curried, data-last, non-lazy partitioning for Python iterables."""

	# I actually wanted to use toolz.partition here, but it seems it inherits the weird python's groupby implementation
	# that will actually create a new entry for the final result when the predicate changes... so you need to sort the
	# initial array. I wonder why they went down that path, it seems very uncomfortable to use - and slow, since it
	# requires sorting first. Mah.

	is_true = []
	is_false = []
	for item in seq:
		if pred(item):
			is_true.append(item)
		else:
			is_false.append(item)
	return is_true, is_false


@curry
def ternary(partial_pred, true_value, false_value, value):
	return true_value if partial_pred(value) else false_value


@curry
def eq(value_1, value_2):
	return value_1 == value_2


@curry
def either(preds, value):
	"""Curried `or` between predicates: `either([pred_1, pred_2])` is a predicate true when at least one of them is."""
	return any(pred(value) for pred in preds)


@curry
def first(array):
	if array is None:
		return None
	return array[0]


def first_or_none(seq):
	return next(iter(seq), None)


@curry
def last(array):
	if array is None:
		return None
	return array[-1]


def lunique(seq):
	return list(unique(seq))


key = first
value = last
