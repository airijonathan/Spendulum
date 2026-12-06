"""Dashboard visuals: Plotly charts plus a small HTML 'meter list'.

Design choices (so they're easy to explain):
- Spending per category is ONE colour, ranked largest first. 15+ categories
  can't each get a colour people can tell apart, and ranking is what matters.
- Budget vs actual is a meter per category, coloured by STATUS (on track /
  near limit / over), always with an icon and a text label, never colour alone.
- Spending and budget share one axis because they're the same unit.
"""

from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go

from . import theme
from .formatting import money, month_label, percent


def _base_layout(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=16, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=theme.SURFACE,
        font=dict(family=theme.FONT_FAMILY, size=13, color=theme.INK),
        hoverlabel=dict(bgcolor=theme.SURFACE, bordercolor=theme.GRID,
                        font=dict(family=theme.FONT_FAMILY, color=theme.INK)),
        bargap=0.35,
        barcornerradius=4,
        showlegend=False,
    )
    return fig


def spending_by_category(table: pd.DataFrame, symbol: str, decimals: int) -> go.Figure | None:
    """Ranked horizontal bars, largest on top."""
    data = table[table["spent"] > 0].sort_values("spent")
    if data.empty:
        return None
    total = data["spent"].sum()
    hover = [f"{money(v, symbol, decimals)} · {percent(v / total)} of spending" for v in data["spent"]]
    fig = go.Figure(go.Bar(
        x=data["spent"], y=data["category"], orientation="h",
        marker=dict(color=theme.BLUE),
        customdata=hover, hovertemplate="<b>%{y}</b><br>%{customdata}<extra></extra>",
    ))
    _base_layout(fig, height=34 * len(data) + 60)
    longest = max(len(c) for c in data["category"])
    fig.update_layout(margin=dict(l=int(longest * 7.5) + 16, r=24, t=8, b=36))
    fig.update_xaxes(automargin=True, showgrid=True, gridcolor=theme.GRID, zeroline=False, showline=True,
                     linecolor=theme.AXIS, tickprefix=symbol, tickformat=",.0f",
                     tickfont=dict(color=theme.INK_2, size=12))
    fig.update_yaxes(automargin=True, showgrid=False, ticks="", ticksuffix="  ",
                     tickfont=dict(color=theme.INK, size=13))
    return fig


def monthly_trend(trend: pd.DataFrame, selected: str, symbol: str, decimals: int,
                  months: int = 12) -> go.Figure | None:
    """Spending per month (bars; the selected month highlighted) vs total budget (line)."""
    trend = trend.tail(months)
    if trend.empty:
        return None
    labels = [month_label(m, short=True) for m in trend["month"]]
    colors = [theme.BLUE if m == selected else theme.BLUE_LIGHT for m in trend["month"]]
    fig = go.Figure()
    fig.add_bar(x=labels, y=trend["spent"], name="Spending", marker=dict(color=colors),
                hovertemplate=f"Spending: {symbol}%{{y:,.{decimals}f}}<extra></extra>")
    if (trend["budget"] > 0).any():
        fig.add_scatter(x=labels, y=trend["budget"], name="Total budget", mode="lines+markers",
                        line=dict(color=theme.BUDGET_LINE, width=2),
                        marker=dict(size=8, color=theme.BUDGET_LINE,
                                    line=dict(color=theme.SURFACE, width=2)),
                        hovertemplate=f"Budget: {symbol}%{{y:,.{decimals}f}}<extra></extra>")
    _base_layout(fig, height=300)
    fig.update_layout(showlegend=True, hovermode="x unified",
                      legend=dict(orientation="h", x=0, y=1.12, font=dict(color=theme.INK_2)),
                      margin=dict(l=72, r=16, t=36, b=40))
    fig.update_yaxes(automargin=True, showgrid=True, gridcolor=theme.GRID, zeroline=False, tickprefix=symbol,
                     tickformat=",.0f", tickfont=dict(color=theme.INK_2, size=12))
    fig.update_xaxes(automargin=True, showline=True, linecolor=theme.AXIS,
                     tickfont=dict(color=theme.INK, size=12))
    return fig


METER_CSS = f"""
<style>
.sp-meters {{ font-family: {theme.FONT_FAMILY}; }}
.sp-row {{ display: grid; grid-template-columns: minmax(120px, 1.2fr) minmax(90px, 2fr) minmax(150px, auto) 118px;
          align-items: center; gap: 14px; padding: 9px 2px; border-bottom: 1px solid {theme.GRID}; }}
.sp-name {{ color: {theme.INK}; font-size: 14px; font-weight: 500; white-space: nowrap;
           overflow: hidden; text-overflow: ellipsis; }}
.sp-track {{ height: 8px; border-radius: 4px; background: {theme.GRID}; overflow: hidden; }}
.sp-fill {{ height: 100%; border-radius: 4px; }}
.sp-fig {{ text-align: right; font-size: 14px; color: {theme.INK}; font-variant-numeric: tabular-nums;
          white-space: nowrap; }}
.sp-fig span {{ color: {theme.INK_2}; font-size: 13px; }}
.sp-status {{ display: flex; align-items: center; gap: 6px; font-size: 13px; color: {theme.INK_2};
             white-space: nowrap; }}
.sp-dot {{ width: 18px; height: 18px; border-radius: 50%; display: inline-flex; align-items: center;
          justify-content: center; font-size: 11px; font-weight: 700; color: #fff; flex: none; }}
@media (max-width: 640px) {{
  .sp-row {{ grid-template-columns: 1fr auto; row-gap: 6px; }}
  .sp-track {{ grid-column: 1 / -1; grid-row: 2; }}
  .sp-status {{ grid-column: 1 / -1; }}
}}
</style>
"""


def meter_list_html(table: pd.DataFrame, symbol: str, decimals: int) -> str:
    """Budget vs actual: one row per category with a meter, figures and status."""
    rows = []
    for _, r in table.iterrows():
        status = r["status"]
        color = theme.STATUS_COLORS[status]
        has_budget = r["budget"] > 0
        share = min(r["spent"] / r["budget"], 1.0) if has_budget and r["spent"] > 0 else 0
        if has_budget:
            figure = (f"<b>{money(r['spent'], symbol, decimals)}</b> "
                      f"<span>of {money(r['budget'], symbol, decimals)}</span>")
            label = (f"{money(-r['remaining'], symbol, decimals)} over" if status == "Over budget"
                     else f"{percent(r['pct_used'])} used")
        else:
            figure = f"<b>{money(r['spent'], symbol, decimals)}</b> <span>no budget</span>"
            label = "No budget"
        dot_text_color = "#0b0b0b" if status == "Near limit" else "#ffffff"
        rows.append(
            f'<div class="sp-row" title="{html.escape(r["category"])}: {html.escape(status)}">'
            f'<div class="sp-name">{html.escape(r["category"])}</div>'
            f'<div class="sp-track"><div class="sp-fill" style="width:{share * 100:.1f}%;background:{color}"></div></div>'
            f'<div class="sp-fig">{figure}</div>'
            f'<div class="sp-status"><span class="sp-dot" style="background:{color};color:{dot_text_color}">'
            f'{theme.STATUS_ICONS[status]}</span>{html.escape(label)}</div>'
            f"</div>"
        )
    return METER_CSS + '<div class="sp-meters">' + "".join(rows) + "</div>"
