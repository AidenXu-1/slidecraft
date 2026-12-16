"""Shared paper-white canvas for routes with selectable stops."""
from html import escape

from course_pages import text_units


def units(label):
    # SVG text cannot soft-wrap. Allow for wider Latin capitals in action labels.
    return text_units(label) + sum(.45 if c in 'MWmw' else .18 if 'A' <= c <= 'Z' else 0
                                   for c in label)


def split(label, width, size):
    """Keep short actions on one line and balance longer ones across two."""
    if '\n' in label or units(label) * size <= width:
        return label.split('\n')
    cuts = [i for i in range(1, len(label)) if label[i] not in '，。；、：！？)）”']
    cut = min(cuts or range(1, len(label)), key=lambda i:
              abs(units(label[:i]) - units(label[i:])) +
              (2 if label[i-1:i+1].isascii() and label[i-1:i+1].isalnum() else 0))
    return [label[:cut], label[cut:]]


def frame(kind, heading, contents, label):
    return (f'<div data-flow="{kind}">{heading}'
            f'<svg class="adaptive-main" viewBox="0 0 1920 1080" role="group" aria-label="{escape(label)}">'
            f'{contents}</svg></div>')


def action(label, active, body):
    return (f'<g class="act{" on" if active else ""}" role="button" tabindex="0" '
            f'aria-pressed="{str(bool(active)).lower()}" aria-label="{escape(label)}">{body}</g>')


def hit(x, y, w, h):
    return f'<rect class="hit" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="9"/>'


def text(value, x, y, cls='label', anchor='middle', size=None):
    font = f' style="font-size:{size:g}px"' if size else ''
    return (f'<text x="{x:g}" y="{y:g}" class="{cls}" text-anchor="{anchor}"{font}>'
            f'{escape(value)}</text>')


def route(d):
    return (f'<path class="route" d="{d}"/><path class="route red" d="{d}" pathLength="1"/>'
            f'<path class="hitpath" d="{d}"/>')


def arrow(d, x, y, angle=0, scale=1):
    return (route(d) + f'<path class="head" transform="translate({x:g} {y:g}) rotate({angle:g}) '
            f'scale({scale:g})" d="M-21 -13 L0 0 L-21 13"/>')
