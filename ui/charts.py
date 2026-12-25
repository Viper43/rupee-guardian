import math

import plotly.graph_objects as go
import streamlit as st

from finance.expense_calculator import month_name
from utils.money_utils import rupees

INK, MUTED, GRID = "#1f1b3d", "#5f5a7a", "#ebe9f5"
MAIN = "#6a4ce2"
MORE, LESS = "#ec4647", "#257de0"


def _short_month(month):
    name, year = month_name(month).split()
    return f"{name[:3]} {year}"


def _short_rupees(value):
    """₹20K, ₹1.5L: short enough for a label on a chart."""
    size = abs(value)
    text = f"{size / 100000:.3g}L" if size >= 100000 else f"{size / 1000:.3g}K" if size >= 1000 else f"{size:.0f}"
    return f"{'-' if value < 0 else ''}₹{text}"


def _round_step(size):
    """The next 1, 2 or 5 times a power of ten, so axis labels are round numbers."""
    power = 10 ** math.floor(math.log10(size))
    return next(step * power for step in (1, 2, 5, 10) if step * power >= size)


def _draw(figure, height, table, key):
    figure.update_layout(
        height=height, margin=dict(l=8, r=8, t=12, b=8), showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=INK, size=13), hoverlabel=dict(bgcolor="#ffffff", bordercolor=GRID, font=dict(color=INK)),
        dragmode=False,
    )
    st.plotly_chart(figure, width="stretch", key=key, config={"displayModeBar": False, "scrollZoom": False})
    with st.expander("Show as a table"):
        st.dataframe(table, hide_index=True, width="stretch")


def spending_by_type(table):
    """Horizontal bars, largest first."""
    rows = table.iloc[::-1]
    figure = go.Figure(go.Bar(
        x=rows["Amount"], y=rows["Type"], orientation="h", width=0.6,
        marker=dict(color=MAIN, cornerradius=4), text=[rupees(value, paise=False) for value in rows["Amount"]],
        textposition="outside", cliponaxis=False,
        customdata=[[rupees(row.Amount), f"{row.Share:g}%", row.Payments] for row in rows.itertuples()],
        hovertemplate="<b>%{y}</b><br>%{customdata[0]}, %{customdata[1]} of spending<br>"
                      "%{customdata[2]} payments<extra></extra>",
    ))
    figure.update_xaxes(visible=False, range=[0, rows["Amount"].max() * 1.22])
    figure.update_yaxes(ticksuffix="  ")
    shown = table.assign(Amount=table["Amount"].map(rupees), Share=table["Share"].map(lambda value: f"{value:g}%"))
    _draw(figure, 60 + 36 * len(rows), shown, "spending_by_type")


def spending_by_month(months, amounts, title, income=None, key="spending_by_month"):
    """One column per month, with income as a dashed line when it is given."""
    labels = [_short_month(month) for month in months]
    figure = go.Figure(go.Bar(
        x=labels, y=amounts, width=min(0.35, 0.07 * len(labels)), marker=dict(color=MAIN, cornerradius=4),
        text=[_short_rupees(value) for value in amounts], textposition="outside", cliponaxis=False,
        customdata=[rupees(value) for value in amounts],
        hovertemplate="<b>%{x}</b><br>" + title + ": %{customdata}<extra></extra>",
    ))
    top = max([*amounts, income or 0, 1])
    if income:
        figure.add_hline(y=income, line=dict(color=MUTED, width=1.5, dash="6px,4px"),
                         annotation_text=f"Income {rupees(income)}", annotation_position="top left",
                         annotation_font=dict(color=MUTED))
    figure.update_yaxes(visible=False, range=[0, top * 1.18])
    figure.update_xaxes(type="category")
    _draw(figure, 290, {"Month": labels, title: [rupees(value) for value in amounts]}, key)


def change_from_usual(changes):
    """Bars to the right for more than usual and to the left for less."""
    rows = [row for row in changes if abs(row["change"]) >= 1][::-1]
    if not rows:
        st.write("Every type was the same as in a usual month.")
        return
    limit = max(abs(row["change"]) for row in rows) * 1.35
    figure = go.Figure(go.Bar(
        x=[row["change"] for row in rows], y=[row["type"] for row in rows], orientation="h", width=0.6,
        marker=dict(color=[MORE if row["change"] > 0 else LESS for row in rows], cornerradius=4),
        text=[f"{'+' if row['change'] > 0 else ''}{rupees(row['change'], paise=False)}" for row in rows],
        textposition="outside", cliponaxis=False,
        customdata=[[rupees(row["spent"]), rupees(row["usual"])] for row in rows],
        hovertemplate="<b>%{y}</b><br>This month: %{customdata[0]}<br>Usual month: %{customdata[1]}<extra></extra>",
    ))
    figure.update_xaxes(visible=False, range=[-limit, limit])
    figure.update_yaxes(ticksuffix="  ")
    figure.add_vline(x=0, line=dict(color=GRID, width=1))
    _draw(figure, 60 + 36 * len(rows), [
        {"Type": row["type"], "This month": rupees(row["spent"]), "Usual month": rupees(row["usual"]),
         "Change": rupees(row["change"])} for row in changes
    ], "change_from_usual")


def savings_projection(table, starts_from_zero):
    """The average as a line, inside a band from the worst to the best month."""
    labels = [_short_month(month) for month in table["month"]]
    name = "Change in savings" if starts_from_zero else "Savings"
    figure = go.Figure()
    for column in ("best", "worst"):
        figure.add_scatter(
            x=labels, y=table[column], mode="lines", line=dict(width=0), hoverinfo="skip",
            fill="tonexty" if column == "worst" else None, fillcolor="rgba(106,76,226,0.12)",
        )
    figure.add_scatter(
        x=labels, y=table["average"], mode="lines", line=dict(color=MAIN, width=2),
        customdata=[[rupees(row.average, False), rupees(row.best, False), rupees(row.worst, False)]
                    for row in table.itertuples()],
        hovertemplate="<b>%{x}</b><br>Like your average month: %{customdata[0]}<br>"
                      "Like your best: %{customdata[1]}<br>Like your worst: %{customdata[2]}<extra></extra>",
    )
    end = table.iloc[-1]
    for column, words in (("best", "Best"), ("average", "Average"), ("worst", "Worst")):
        figure.add_annotation(x=labels[-1], y=end[column], text=f"{words} {_short_rupees(end[column])}",
                              showarrow=False, xanchor="left", xshift=8, font=dict(color=INK))
    figure.update_xaxes(type="category", showgrid=False, nticks=7)
    low, high = min(table["worst"].min(), 0), max(table["best"].max(), 1)
    step = _round_step((high - low) / 6)
    ticks = [step * number for number in range(math.ceil(low / step), math.floor(high / step) + 1)]
    figure.update_yaxes(gridcolor=GRID, zeroline=True, zerolinecolor=MUTED, zerolinewidth=1,
                        tickvals=ticks, ticktext=[_short_rupees(value) for value in ticks])
    figure.update_layout(hovermode="x")
    _draw(figure, 340, {
        "Month": labels,
        f"{name}, average month": table["average"].map(rupees),
        "Best month": table["best"].map(rupees),
        "Worst month": table["worst"].map(rupees),
    }, "savings_projection")
