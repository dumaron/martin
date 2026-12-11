from dataclasses import dataclass

import plotly.graph_objects as go

GRID_COLOR = '#cccccc'
SPINE_COLOR = '#999999'
TEXT_COLOR = '#1a1a1a'
MUTED_TEXT_COLOR = '#666666'
SANS_FONT_STACK = ['Public Sans']

FIGURE_FONT_STACK = "'Berkeley Mono', 'SF Mono', 'Courier New', monospace"


@dataclass(frozen=True)
class FigureStyle:
	"""
	The colors of an old-school figure, in the spirit of gnuplot and classic matplotlib: a boxed frame with inward
	ticks on every side, a dotted grid and a monospace font.
	"""

	ink: str
	paper: str
	grid: str
	colorway: tuple[str, ...]

	def boxed_axis(self) -> dict:
		return {
			'showline': True,
			'linecolor': self.ink,
			'linewidth': 1,
			'mirror': 'allticks',
			'ticks': 'inside',
			'ticklen': 7,
			'tickwidth': 1,
			'tickcolor': self.ink,
			'minor': {'ticks': 'inside', 'ticklen': 3, 'tickcolor': self.ink, 'showgrid': False},
			'showgrid': True,
			'gridcolor': self.grid,
			'griddash': 'dot',
			'gridwidth': 1,
			'zeroline': True,
			'zerolinecolor': self.ink,
			'zerolinewidth': 1,
			'showspikes': True,
			'spikecolor': self.ink,
			'spikethickness': 1,
			'spikedash': 'dot',
			'title': {'standoff': 12},
			'automargin': True,
		}

	def template(self) -> go.layout.Template:
		return go.layout.Template(
			layout={
				'font': {'family': FIGURE_FONT_STACK, 'size': 12, 'color': self.ink},
				'title': {'x': 0.5, 'xanchor': 'center', 'font': {'size': 14}},
				'paper_bgcolor': self.paper,
				'plot_bgcolor': self.paper,
				'colorway': self.colorway,
				'margin': {'l': 24, 'r': 32, 't': 56, 'b': 24},
				'xaxis': self.boxed_axis(),
				'yaxis': {**self.boxed_axis(), 'rangemode': 'tozero'},
				'legend': {
					'x': 0.99,
					'y': 0.98,
					'xanchor': 'right',
					'yanchor': 'top',
					'bgcolor': self.paper,
					'bordercolor': self.ink,
					'borderwidth': 1,
				},
				'hoverlabel': {
					'bgcolor': self.paper,
					'bordercolor': self.ink,
					'font': {'family': FIGURE_FONT_STACK, 'color': self.ink},
				},
			},
			data={'scatter': [go.Scatter(line={'width': 1.5}, marker={'size': 7, 'line': {'width': 1.5}})]},
		)


LIGHT_FIGURE = FigureStyle(
	ink='#000000',
	paper='#ffffff',
	grid='#a0a0a0',
	colorway=('#b2182b', '#009e73', '#257de0', '#9400d3'),
)

DARK_FIGURE = FigureStyle(
	ink='#e8e2d6',
	paper='#1a1815',
	grid='#5c574f',
	colorway=('#e5484d', '#00a888', '#338ced', '#9887ef'),
)

OLD_SCHOOL_CONFIG = {'displaylogo': False, 'displayModeBar': False, 'responsive': True}
