# Conventions and best practices

## Folder organization

Unlike Django standard conventions, this app uses a different folder organization. This is mostly because I want to split the 
app into a logic business core, where all the models and logic are, and multiple presentation layers.

More precisely:
1. All the business logic is in the `core` folder
2. All the presentation logic is in the `apps` folder
3. The website is in the `apps/website` folder
4. The code relative to the Telegram bot is in the `apps/telegram` folder
5. The jobs app, which runs background jobs on its own, is in the `apps/jobs` folder: its jobs live in `apps/jobs/jobs`, its `crontab` enqueues them and `manage.py run_jobs` executes them

## Page abstraction for views

Instead of standard Django views + `urlpatterns`, this project uses a `Page` class (`apps/website/pages/page.py`) that groups all views for a single page and generates URLs automatically.

Each page lives in its own module under `apps/website/pages/<name>/` with:
- `__init__.py` — re-exports from the module
- `<name>.py` — a `page` instance and view functions
- `<name>.html` — the main template (plus any partial templates)

A page module creates a `Page` instance and registers views with decorators:

```python
page = Page(name='task_list_page', base_route='pages/tasks')

@page.main
def main_render(request):
    return render(request, 'task_list/task_list.html')

@page.action('create')
def create(request):
    ...

@page.partial('add-form')
def add_form(request):
    return render(request, 'task_list/add_form.html')
```

The `Page` class automatically applies `@login_required` and the correct HTTP method decorator (`@require_GET` / `@require_POST`) to all registered views. In `urls.py`, pages are registered by spreading `get_urls()`:

```python
urlpatterns = [
    *pages.task_list.page.get_urls(),
]
```

Key conventions:
1. Page names end with `_page` (e.g. `task_list_page`)
2. `@page.main` registers the main GET render, URL name: `{name}.main_render`
3. `@page.action(sub_route)` registers a POST handler, URL name: `{name}.actions.{fn_name}`
4. `@page.partial(sub_route)` registers a GET HTMX partial, URL name: `{name}.partials.{fn_name}`
5. Actions can override the HTTP method with `@page.action('pdf', method='GET')`
6. Routes can be fully overridden with the `route=` kwarg: `@page.action(route='models/project/do-thing')`
7. There are no views that accept both POST and GET

### Validating action input

Views receive raw strings from `request.POST` / `request.GET`. Validate the raw value *before* casting it, and reject bad input explicitly by returning `HttpResponseBadRequest('<message>')` — never let a cast decide the outcome, and never silently skip the work and redirect as if it succeeded.

```python
rating = request.POST.get('rating')
if rating not in ('1', '2', '3', '4'):
    return HttpResponseBadRequest('Invalid flashcard rating')

review_flashcard(flashcard, int(rating))
```

Casting first (`int(request.POST.get('rating'))`) turns a missing or non-numeric field into a `TypeError` / `ValueError` and a 500. Guarding with `if value in (...): do_work()` and falling through to the redirect hides the failure from the user, who just sees the unchanged page.

For anything beyond a couple of fields, use a Django `Form` and return `HttpResponseBadRequest('Invalid form data')` when `form.is_valid()` fails — see `create_ynab_transaction` in `apps/website/pages/pair_transactions/pair_transactions.py`. Object lookups keep using `get_object_or_404`.

## Page layouts

Every page fills its `content` block with one of two layouts, styled in `apps/website/static/styles/layout.css`:

1. **Sheet**: an `<article class="sheet">` of fixed width, the white sheet of paper, optionally followed by an
   `<aside class="sheet-margin">` holding the blocks that complement it (notes, suggestions). The
   space right of the sheet is grey whether the margin has blocks or not, so the page visibly ends there.
2. **Wide**: a single `<article class="wide">` taking the whole width, for charts and wide tables.

```html
{% block content %}
    <article class="sheet">
        {% include "page_header/partial_page_header.html" %}
    </article>
    <aside class="sheet-margin">
        …
    </aside>
{% endblock %}
```

## Components

A piece of UI that is shown in more than one pages does not belong to them, so it lives in
`apps/website/components/<name>/` rather than under `apps/website/pages/`: the Python module and its
`partial_*.html`. That directory is on the template search path, so a page includes it as
`{% include "<name>/partial_<name>.html" %}`. The CSS stays in `apps/website/static/styles/` with every
other stylesheet.

A component is markup plus the helper a view uses to build its context. It registers no routes of its own:
an action belongs to the page that triggers it, duplicated across pages if need be.

### Page header

A page opens with a header: its title, the pages connected to it, and its actions. Martin's pages form a graph
rather than a tree, so the header shows no breadcrumbs: a bank file import is connected both to the list of all
imports and to its bank account, and neither is its parent. Each connected page has a `kind` (`List`,
`Parent project`, `Bank account`…), and links of the same kind are shown together under one small grey label.

The last group, "Actions", holds the pages that create or edit something: "Add X" on a list, "Edit X" on a
detail. They are plain links like the others, told apart by a red icon (`add`, `edit` or `upload`). Creation
pages are reached from these actions, not from the sidebar.

Build the header in the view with `page_header`, `connected` and `action`
(`apps/website/components/page_header/page_header.py`) and put it in the context under `page_header`:

```python
from apps.website.components.page_header import action, connected, page_header

@page.main
def main_render(request, bank_file_import_id):
	...
	return render(request, 'bank_file_import_detail/bank_file_import_detail.html', {
		...,
		'page_header': page_header(
			f'Bank file import #{bank_file_import.id}',
			links=[connected('List', 'All bank imports', 'bank_file_import_list_page.main_render')],
			actions=[action('Import another file', 'upload', 'bank_export_import_page.main_render')],
		),
	})
```

Then include the partial at the top of the article, in place of the `<h1>`, in both the sheet and the wide layout:

```html
{% block content %}
    <article class="sheet">
        {% include "page_header/partial_page_header.html" %}
        …
    </article>
{% endblock %}
```

## Python style

### Prefer `list(map(...))` / `list(filter(...))` over list comprehensions

This codebase favors functional-style sequence transformations. Do not use list comprehensions of the form `[expr for x in xs]` or `[x for x in xs if pred]`.

| Avoid                                              | Prefer                                              |
|----------------------------------------------------|-----------------------------------------------------|
| `[f(x) for x in xs]`                               | `list(map(f, xs))`                                  |
| `[x for x in xs if pred(x)]`                       | `list(filter(pred, xs))`                            |
| `[f(x) for x in xs if pred(x)]`                    | `list(map(f, filter(pred, xs)))`                    |
| `[x for x in iterable]` (pure materialisation)     | `list(iterable)`                                    |

Drop the outer `list(...)` when the consumer already accepts any iterable — e.g. `str.join`, `sum`, `any`, `all`, `set`, `tuple`, `bulk_create`. In those cases `', '.join(map(f, xs))` is preferred over `', '.join(list(map(f, xs)))`.

This convention applies to **list** comprehensions only. Dict comprehensions (`{k: v for ...}`) and set comprehensions (`{x for ...}`) remain idiomatic and are unchanged.

### Use `pipe` when multiple transformation occurs over a single variable

On top of what said in the previous chapter about list comprehension, this codebase should also use `pipe` - exported from the
core `fp` module - when multiple sequential transformation are in place. That does _not_ mean `pipe` and curried function
should be used anywhere: try to make the call when using it or not makes the end code more readable.

### An example piece of code I'm proud of

```python
### FILLING QUERY VARIABLES FROM RESULTS ###

type Result = dict[str, str | None]  # variable name (no `$`) -> value, None if an optional row didn't match
type Fact = tuple[str, str, str]  # (subject, predicate, object)


def matched_facts(query: str, results: list[Result]) -> list[Fact]:
	"""
	Return the distinct facts behind the given results.
	Each query row is filled with each result's values; optional rows that didn't match are dropped.
	"""

	def bound(term: Term, result: Result) -> str | None:
		return result[term.text] if term.is_variable else term.text

	def bound_fact(pair: tuple[Result, Row]) -> tuple[str | None, str, str | None]:
		result, row = pair
		return bound(row.subject, result), row.predicate, bound(row.object, result)

	drop_optionals_missing_matches = lfilter(lambda fact: None not in fact)

	return pipe(
		product(results, parse(query)),  # Iterator[tuple[Result, Row]]
		lmap(bound_fact),  #               list[tuple[str | None, str, str | None]]
		drop_optionals_missing_matches,  # list[Fact]
		lunique,  #                        list[Fact]
	)

```

In the piece of code above you can find many interesting elements that, composed together, creates readable code - at least for my eyes. And in this codebase we're maximizing readability for only one user - myself.

- variables and functions are typed
- function names can be long, if it helps to explain what they do
- helper functions are welcome, but they should not pollute the main scope if they're used only to make a function more readable
- main functions should be commented
- some additional types are welcome if they make function safer and easier to read, but they should be close to the functions that requires them
- inline function definition thanks to currying is welcome, actually encouraged (look at `drop_optionals_missing_matches`)
- `pipe` used when it makes sense: in this case it helps me see how we're basically chaining a set of transformations on top of the input
- the comments for types are optional, but they made it easier for me to grasp the transformations since I'm still confused by Python's data structures

## PDF reports
PDF reports are generated via typst. The example report is `apps/website/pages/monthly_report/report_renderer.py`.

A few notes on them:
- There is a header, and then every report is composed of "sections", which are implemented by python functions returning
    a typst string
- Every report starts by fetching all the data it needs from the database; it is up to every section to filter / manipulate
    the big set of data as needed
