from django.db import migrations, models


def text_into_content(apps, schema_editor):
	Flashcard = apps.get_model('core', 'Flashcard')
	FlashcardGenerator = apps.get_model('core', 'FlashcardGenerator')

	flashcards = list(Flashcard.objects.all())
	for flashcard in flashcards:
		flashcard.content = {'question': flashcard.question, 'answer': flashcard.answer}
	Flashcard.objects.bulk_update(flashcards, ['content'])

	generators = list(FlashcardGenerator.objects.all())
	for generator in generators:
		generator.templates = {'question': generator.question_template, 'answer': generator.answer_template}
	FlashcardGenerator.objects.bulk_update(generators, ['templates'])


def content_into_text(apps, schema_editor):
	Flashcard = apps.get_model('core', 'Flashcard')
	FlashcardGenerator = apps.get_model('core', 'FlashcardGenerator')

	if Flashcard.objects.exclude(kind='text').exists():
		raise RuntimeError('Only text flashcards have a question and an answer: delete the other kinds first')

	flashcards = list(Flashcard.objects.all())
	for flashcard in flashcards:
		flashcard.question = flashcard.content['question']
		flashcard.answer = flashcard.content['answer']
	Flashcard.objects.bulk_update(flashcards, ['question', 'answer'])

	if FlashcardGenerator.objects.exclude(kind='text').exists():
		raise RuntimeError('Only text generators have question and answer templates: delete the other kinds first')

	generators = list(FlashcardGenerator.objects.all())
	for generator in generators:
		generator.question_template = generator.templates['question']
		generator.answer_template = generator.templates['answer']
	FlashcardGenerator.objects.bulk_update(generators, ['question_template', 'answer_template'])


class Migration(migrations.Migration):
	dependencies = [
		('core', '0048_job_executions'),
	]

	operations = [
		migrations.AddField(
			model_name='flashcard',
			name='kind',
			field=models.CharField(default='text', max_length=40),
		),
		migrations.AddField(
			model_name='flashcard',
			name='content',
			field=models.JSONField(null=True),
		),
		migrations.AddField(
			model_name='flashcardgenerator',
			name='kind',
			field=models.CharField(default='text', max_length=40),
		),
		migrations.AddField(
			model_name='flashcardgenerator',
			name='templates',
			field=models.JSONField(null=True),
		),
		migrations.RunPython(text_into_content, content_into_text),
		migrations.AlterField(
			model_name='flashcard',
			name='content',
			field=models.JSONField(),
		),
		migrations.AlterField(
			model_name='flashcardgenerator',
			name='templates',
			field=models.JSONField(),
		),
		migrations.AlterField(
			model_name='flashcard',
			name='question',
			field=models.TextField(default=''),
		),
		migrations.AlterField(
			model_name='flashcard',
			name='answer',
			field=models.TextField(default=''),
		),
		migrations.AlterField(
			model_name='flashcardgenerator',
			name='question_template',
			field=models.TextField(default=''),
		),
		migrations.AlterField(
			model_name='flashcardgenerator',
			name='answer_template',
			field=models.TextField(default=''),
		),
		migrations.RemoveField(model_name='flashcard', name='question'),
		migrations.RemoveField(model_name='flashcard', name='answer'),
		migrations.RemoveField(model_name='flashcardgenerator', name='question_template'),
		migrations.RemoveField(model_name='flashcardgenerator', name='answer_template'),
	]
