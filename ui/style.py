from html import escape

import streamlit as st

CSS = """
<style>
.block-container {padding-top: 3.2rem; max-width: 1180px;}
.rg-cards {display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin: 4px 0 10px;}
.rg-cards.routes {grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));}
.rg-card {background: #fff; border: 1px solid #e4e1f3; border-radius: 12px; padding: 16px 18px;}
.rg-card .label {color: #5f5a7a; font-size: .88rem;}
.rg-card .value {color: #1f1b3d; font-size: 1.6rem; font-weight: 650; line-height: 1.35; overflow-wrap: anywhere;}
.rg-card .note {color: #5f5a7a; font-size: .84rem;}
.rg-card.income {background: #effaf3; border-color: #cfeeda;}
.rg-card.spent {background: #fdf0f1; border-color: #f6d5d8;}
.rg-card.left {background: #f3f0fe; border-color: #dcd4fa;}
.rg-card.budget {background: #eef5fe; border-color: #cfe1fa;}
.rg-insight {background: #fff; border: 1px solid #e4e1f3; border-radius: 10px; padding: 10px 14px;}
.rg-insight .tag {font-size: .78rem; font-weight: 650; color: #5f5a7a;}
.rg-insight .title {font-weight: 600; color: #1f1b3d;}
.rg-insight .detail {color: #5f5a7a; font-size: .9rem;}
.rg-meter {margin-bottom: 12px;}
.rg-meter .top {display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; font-size: .92rem;}
.rg-meter .track {background: #e6e1fb; border-radius: 6px; height: 8px; margin-top: 5px; overflow: hidden;}
.rg-meter .fill {background: #6a4ce2; height: 8px; border-radius: 6px;}
.rg-meter.over .track {background: #f8d9d9;}
.rg-meter.over .fill {background: #dc3c3d;}
.rg-route {background: #fff; border: 1px solid #e4e1f3; border-radius: 12px; padding: 16px 18px;}
.rg-route.best {border: 2px solid #6a4ce2; background: #f3f0fe;}
.rg-route .name {font-weight: 650; font-size: 1.08rem; color: #1f1b3d;}
.rg-route .badge {background: #5b3fd6; color: #fff; border-radius: 20px; padding: 2px 10px; font-size: .76rem;
  font-weight: 600; margin-left: 8px; white-space: nowrap;}
.rg-route .cut, .rg-route .line {color: #5f5a7a; font-size: .9rem;}
.rg-route .free {color: #1f1b3d; font-size: 1.6rem; font-weight: 650; margin-top: 8px; overflow-wrap: anywhere;}
.rg-route .per {color: #5f5a7a; font-size: .84rem; margin-bottom: 8px;}
.rg-option {background: #fff; border: 1px solid #e4e1f3; border-radius: 12px; padding: 14px 16px; font-size: .9rem; color: #5f5a7a;}
.rg-option .name {font-weight: 600; font-size: 1rem; color: #1f1b3d; margin-bottom: 4px;}
.rg-option b {color: #1f1b3d; font-weight: 600;}
</style>
"""

INSIGHT_TAGS = {"warning": "⚠ Watch", "good": "✓ Good", "info": "ℹ Note"}


def cards(items):
    """Coloured figure cards. Each item is (kind, label, value, note)."""
    body = "".join(
        f'<div class="rg-card {kind}"><div class="label">{escape(label)}</div>'
        f'<div class="value">{escape(value)}</div><div class="note">{escape(note)}</div></div>'
        for kind, label, value, note in items
    )
    st.html(f'<div class="rg-cards">{body}</div>')


def insight_list(insights):
    for item in insights:
        st.html(
            f'<div class="rg-insight"><div class="tag">{INSIGHT_TAGS[item["kind"]]}</div>'
            f'<div class="title">{escape(item["title"])}</div><div class="detail">{escape(item["detail"])}</div></div>'
        )


def route_cards(routes):
    """The routes side by side. The best one has a border and a badge."""
    body = "".join(
        f'<div class="rg-route {"best" if route["badge"] else ""}"><div class="name">{escape(route["name"])}'
        f'{f"<span class=badge>{escape(route['badge'])}</span>" if route["badge"] else ""}</div>'
        f'<div class="cut">{escape(route["cut"])}</div><div class="free">{escape(route["free"])}</div>'
        f'<div class="per">free to save each month</div>'
        + "".join(f'<div class="line">{escape(line)}</div>' for line in route["lines"]) + "</div>"
        for route in routes
    )
    st.html(f'<div class="rg-cards routes">{body}</div>')


def option_cards(options):
    """Places to keep money, each with its risk, its strong point and what to watch."""
    body = "".join(
        f'<div class="rg-option"><div class="name">{escape(option["option"])}</div>'
        f'<div><b>Risk:</b> {escape(option["risk"])}</div><div><b>Good:</b> {escape(option["good"])}</div>'
        f'<div><b>Watch:</b> {escape(option["watch"])}</div></div>'
        for option in options
    )
    st.html(f'<div class="rg-cards">{body}</div>')


def meter(label, text, used_percent, over=False):
    """A labelled progress bar. It turns red, and its text says so, when a limit is passed."""
    width = max(0, min(used_percent, 100))
    st.html(
        f'<div class="rg-meter {"over" if over else ""}"><div class="top"><span>{escape(label)}</span>'
        f'<span>{escape(text)}</span></div><div class="track"><div class="fill" style="width:{width:.1f}%"></div></div></div>'
    )
