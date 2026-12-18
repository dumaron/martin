import datetime as dt
from operator import attrgetter

import plotly.graph_objects as go
from django import forms
from django.shortcuts import render
from django.utils.safestring import mark_safe

from apps.website.components.page_header import connected, page_header
from apps.website.pages.page import Page
from apps.website.utils.charts import LIGHT_FIGURE, OLD_SCHOOL_CONFIG
from core.models.bank_account import BankAccount, DailyBalance, get_first_booking_day, sum_daily_balances
from core.utils.fp import either, lfilter, lmap

type Timeline = list[DailyBalance]

GROUPINGS = [('day', 'Day'), ('month', 'Month')]
ACCOUNT_KINDS = [('shared', 'Shared'), ('personal', 'Personal')]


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
			'grouping': 'month',
			'account_kind': 'shared',
			'start_date': (dt.date.today() - dt.timedelta(days=365)).isoformat(),
			'until_today': 'on',
		}


def end_of_each_month(timeline: Timeline) -> Timeline:
	"""
	Keep only the last day of each month of the timeline: a balance is a stock, so a month is worth what it is left
	with at its end. A month not ended yet is worth its last available day.
	"""

	def is_end_of_month(daily_balance: DailyBalance) -> bool:
		return (daily_balance.day + dt.timedelta(days=1)).day == 1

	def is_last_available(daily_balance: DailyBalance) -> bool:
		return daily_balance == timeline[-1]

	return lfilter(either([is_end_of_month, is_last_available]), timeline)


def balance_trend_chart(timeline: Timeline, grouping: str, title: str) -> str:
	"""
	Plotly chart of a balance over time. Grouped by day, each balance holds until the next one; grouped by month, the
	line goes through the end of each month.
	"""
	points = timeline if grouping == 'day' else end_of_each_month(timeline)

	figure = go.Figure(
		go.Scatter(
			x=lmap(attrgetter('day'), points),
			y=lmap(attrgetter('balance'), points),
			mode='lines',
			line={'shape': 'hv' if grouping == 'day' else 'linear'},
			hovertemplate='%{y:,.2f} €<extra></extra>',
		)
	)
	figure.update_layout(
		template=LIGHT_FIGURE.template(),
		title={'text': title},
		height=540,
		hovermode='x unified',
		xaxis={'title': {'text': 'Date'}},
		yaxis={'title': {'text': 'Balance [€]'}, 'tickformat': ',.0f'},
	)

	return figure.to_html(full_html=False, include_plotlyjs=False, config=OLD_SCHOOL_CONFIG)


def _header():
	return page_header(
		'Account balance trend',
		links=[connected('Analysis', 'Monthly report (shared)', 'monthly_report_page.main_render')],
	)


page = Page(name='account_balance_trend_page', base_route='pages/finances/account-balance-trend')


@page.main
def main_render(request):
	form = BalanceTrendForm(request.GET or BalanceTrendForm.default_data())

	if not form.is_valid():
		return render(
			request,
			'account_balance_trend/account_balance_trend.html',
			{'form': form, 'page_header': _header()},
			status=400,
		)

	grouping, account_kind = form.cleaned_data['grouping'], form.cleaned_data['account_kind']
	accounts = list(BankAccount.objects.filter(personal=account_kind == 'personal').order_by('id'))

	today = dt.date.today()
	start_date = (
		get_first_booking_day(accounts) or today
		if form.cleaned_data['from_beginning']
		else form.cleaned_data['start_date']
	)
	end_date = today if form.cleaned_data['until_today'] else form.cleaned_data['end_date']

	timeline = sum_daily_balances(
		lmap(lambda account: account.get_daily_balances(start_date, end_date), accounts)
	)
	title = f'{dict(ACCOUNT_KINDS)[account_kind]} money, end of each {grouping}'
	chart = balance_trend_chart(timeline, grouping, title) if timeline else None

	return render(
		request,
		'account_balance_trend/account_balance_trend.html',
		{'form': form, 'chart': mark_safe(chart) if chart else None, 'page_header': _header()},
	)
