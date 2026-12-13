import datetime as dt
from itertools import groupby
from operator import attrgetter

import plotly.graph_objects as go
from django import forms
from django.shortcuts import render
from django.utils.safestring import mark_safe

from apps.website.pages.page import Page
from apps.website.utils.charts import LIGHT_FIGURE, OLD_SCHOOL_CONFIG
from core.constants import UNICREDIT_BANK_ACCOUNT_ID
from core.models import BankAccount
from core.models.bank_account import DailyBalance
from core.models.bank_account_pot import BankAccountPot
from core.utils.fp import lfilter, lmap

type Timeline = list[DailyBalance]

GROUPINGS = [('day', 'Day'), ('week', 'Week'), ('month', 'Month')]
ACCOUNT_KINDS = [('shared', 'Shared'), ('personal', 'Personal')]

FIGURE = LIGHT_FIGURE


class BalanceTrendForm(forms.Form):
	grouping = forms.ChoiceField(choices=GROUPINGS, label='Group by', widget=forms.RadioSelect)
	account_kind = forms.ChoiceField(choices=ACCOUNT_KINDS, label='Bank account', widget=forms.RadioSelect)
	start_date = forms.DateField(
		required=False, label='From', widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')
	)
	from_beginning = forms.BooleanField(
		required=False,
		label='from the beginning',
		widget=forms.CheckboxInput(attrs={'data-disables': 'start_date'}),
	)
	end_date = forms.DateField(
		required=False, label='To', widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')
	)
	until_today = forms.BooleanField(
		required=False,
		label='today',
		widget=forms.CheckboxInput(attrs={'data-disables': 'end_date'}),
	)

	def clean(self):
		cleaned_data = super().clean()

		if not cleaned_data.get('from_beginning') and not cleaned_data.get('start_date'):
			self.add_error('start_date', 'Pick a date, or start from the beginning.')
		if not cleaned_data.get('until_today') and not cleaned_data.get('end_date'):
			self.add_error('end_date', 'Pick a date, or end today.')

		start_date = None if cleaned_data.get('from_beginning') else cleaned_data.get('start_date')
		end_date = dt.date.today() if cleaned_data.get('until_today') else cleaned_data.get('end_date')
		if start_date and end_date and start_date > end_date:
			raise forms.ValidationError('The initial date must come before the final date.')

		return cleaned_data

	@staticmethod
	def default_data() -> dict[str, str]:
		return {
			'grouping': 'week',
			'account_kind': 'shared',
			'start_date': (dt.date.today() - dt.timedelta(days=365)).isoformat(),
			'until_today': 'on',
		}


def end_of_each_period(grouping: str, timeline: Timeline) -> Timeline:
	"""
	Keep only the last day of each week or month of the timeline: a balance is a stock, so a period is worth what it
	is left with at its end.
	"""

	def period_of(day: dt.date) -> dt.date:
		match grouping:
			case 'week':
				return day - dt.timedelta(days=day.weekday())
			case 'month':
				return day.replace(day=1)
			case _:
				return day

	return list({period_of(daily_balance.day): daily_balance for daily_balance in timeline}.values())


def balance_trend_chart(pot: BankAccountPot, timeline: Timeline, grouping: str, title: str) -> str:
	"""
	Plotly chart of the balance of the pot over time, dotted while Unicredit still holds part of its money.
	When grouped by day, days whose balance has been read from a bank export are marked, as they are the only ones not
	reconstructed: grouped by week or month, the line goes through the end of each period instead.
	"""
	line_shape = 'hv' if grouping == 'day' else 'linear'

	def holders_label(day: dt.date) -> str:
		return ' + '.join(map(attrgetter('name'), pot.get_holders_on(day)))

	def segments_of(points: Timeline) -> list[tuple[str, Timeline]]:
		def joined_to_next(pair: tuple[tuple[str, Timeline], tuple[str, Timeline] | None]) -> tuple[str, Timeline]:
			(label, run), following = pair
			return (label, [*run, following[1][0]]) if following else (label, run)

		runs = lmap(
			lambda label_and_run: (label_and_run[0], list(label_and_run[1])),
			groupby(points, lambda point: holders_label(point.day)),
		)
		return lmap(joined_to_next, zip(runs, [*runs[1:], None]))

	def held_by_unicredit(day: dt.date) -> bool:
		return UNICREDIT_BANK_ACCOUNT_ID in map(attrgetter('id'), pot.get_holders_on(day))

	segments = segments_of(end_of_each_period(grouping, timeline))
	color = FIGURE.colorway[0]

	def segment_line(segment: tuple[str, Timeline]) -> go.Scatter:
		label, points = segment
		return go.Scatter(
			x=lmap(attrgetter('day'), points),
			y=lmap(attrgetter('balance'), points),
			name=label,
			legendgroup=label,
			mode='lines',
			line={
				'color': color,
				'shape': line_shape,
				'dash': 'dot' if held_by_unicredit(points[0].day) else 'solid',
			},
			hovertemplate='%{y:,.2f} €',
		)

	def bank_export_markers() -> go.Scatter:
		from_imports = lfilter(attrgetter('from_import'), timeline)
		return go.Scatter(
			x=lmap(attrgetter('day'), from_imports),
			y=lmap(attrgetter('balance'), from_imports),
			name='Bank export',
			showlegend=False,
			mode='markers',
			marker={
				'color': color,
				'symbol': 'square-open',
			},
			hovertemplate='%{y:,.2f} € from bank export',
		)

	figure = go.Figure(lmap(segment_line, segments))
	if grouping == 'day':
		figure.add_trace(bank_export_markers())

	figure.update_layout(
		template=FIGURE.template(),
		title={'text': title},
		height=540,
		hovermode='x unified',
		showlegend=len(segments) > 1,
		xaxis={'title': {'text': 'Date'}},
		yaxis={'title': {'text': 'Balance [€]'}, 'tickformat': ',.0f'},
	)

	return figure.to_html(full_html=False, include_plotlyjs=False, config=OLD_SCHOOL_CONFIG)


page = Page(name='account_balance_trend_page', base_route='pages/finances/account-balance-trend')


@page.main
def main_render(request):
	form = BalanceTrendForm(request.GET or BalanceTrendForm.default_data())

	if not form.is_valid():
		return render(request, 'account_balance_trend/account_balance_trend.html', {'form': form}, status=400)

	grouping, account_kind = form.cleaned_data['grouping'], form.cleaned_data['account_kind']
	pot = BankAccountPot(list(BankAccount.objects.filter(personal=account_kind == 'personal').order_by('id')))

	today = dt.date.today()
	start_date = (
		pot.get_first_known_day() or today
		if form.cleaned_data['from_beginning']
		else form.cleaned_data['start_date']
	)
	end_date = today if form.cleaned_data['until_today'] else form.cleaned_data['end_date']

	timeline = pot.get_daily_balances(start_date, end_date)
	title = f'{dict(ACCOUNT_KINDS)[account_kind]} money, end of each {grouping}'
	chart = balance_trend_chart(pot, timeline, grouping, title) if timeline else None

	return render(
		request,
		'account_balance_trend/account_balance_trend.html',
		{'form': form, 'chart': mark_safe(chart) if chart else None},
	)
