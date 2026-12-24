from django.db import models

from core import hkm
from core.hkm.hkmq import VARIABLE
from core.models.flashcard_kind import KINDS, TEXT, Content, FlashcardKind
from core.utils.fp import lmap


def template_variables(template):
	return set(map(lambda variable: variable[1:], VARIABLE.findall(template)))


def fill(template, row):
	return VARIABLE.sub(lambda match: row[match[0][1:]], template)


class FlashcardGenerator(models.Model):
	name = models.CharField(max_length=200)
	query = models.TextField()
	kind = models.CharField(max_length=40, default=TEXT.name)
	templates = models.JSONField()
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		db_table = 'flashcard_generators'

	def __str__(self):
		return self.name

	def card_kind(self) -> FlashcardKind:
		return KINDS[self.kind]

	def template_errors(self) -> dict[str, str]:
		try:
			variables = set(hkm.query_variables(self.query))
		except hkm.QueryError as error:
			return {'query': str(error)}

		unknown = {field: template_variables(template) - variables for field, template in self.templates.items()}
		return {
			field: f'Not in the query: ${", $".join(sorted(names))}' for field, names in unknown.items() if names
		}

	def cards(self) -> list[Content]:
		used = set().union(*map(template_variables, self.templates.values()))
		rows = filter(lambda row: None not in map(row.get, used), hkm.run_query(self.query))
		return lmap(lambda row: {field: fill(template, row) for field, template in self.templates.items()}, rows)
