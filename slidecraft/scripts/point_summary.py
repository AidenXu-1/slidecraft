"""One row of equal-weight, short points with a shared heading."""

from html import escape

from course_pages import line_count, words


LAYOUT_ID = 'point-summary'
LAYOUT = ('横排要点', '同一主题下的并列短项，可用于要点汇总和总结回顾')
RULE = '上方为总标题，同级短项横排。相邻两项之间加细竖线，按项数和文字长度给各项留白。'
EXAMPLE = {
    '标题': '并列要点的共同主题',
    '条目': [
        {'标题': '要点一', '说明': '第一项简述'},
        {'标题': '要点二', '说明': '第二项简述'},
        {'标题': '要点三', '说明': '第三项简述'},
        {'标题': '要点四', '说明': '第四项简述'},
    ],
}

# Width of the row, inline padding per item, and title and note font sizes.
# Keep these values in step with point-summary.css.
ROW_METRICS = {
    2: (1120, 44, 54, 36),
    3: (1392, 40, 52, 35),
    4: (1584, 34, 50, 35),
    5: (1680, 27, 44, 33),
    6: (1680, 24, 40, 30),
}


def fits(entries):
    """Keep short items on one line and leave room around each separator."""
    count = len(entries)
    if count not in ROW_METRICS:
        return False

    width, padding, title_size, note_size = ROW_METRICS[count]
    available = width / count - 2 * padding - 16
    for item in entries:
        title = item.get('标题', '')
        notes = [item[key] for key in ('说明', '例子') if item.get(key)]
        if not title or line_count(title, available / title_size) > 1:
            return False
        if len(notes) > 1 or any(line_count(note, available / note_size) > 1 for note in notes):
            return False
    return True


def body(row):
    from adaptive_pages import head, items

    entries = items(row.get('条目'))
    if not fits(entries):
        raise ValueError('横排要点需用两至六项短标题和短说明')

    words(row.get('标题'), '总标题')
    points = []
    for item in entries:
        title = escape(item['标题'])
        note = escape(item.get('说明') or item.get('例子', ''))
        detail = f'<p data-measure>{note}</p>' if note else ''
        points.append(f'<li><h2 data-measure>{title}</h2>{detail}</li>')

    footer = words(row.get('页尾'), '页尾', required=False)
    footer_markup = f'<p class="adaptive-foot point-summary-foot" data-measure>{escape(footer)}</p>' if footer else ''
    action = ''
    if footer:
        # Short prompts get the larger closing treatment. Leave room for longer entries.
        roomy = (line_count(row['标题'], 16) == 1 and not row.get('说明')
                 and line_count(row['页尾'], 28) == 1 and len(entries) <= 4
                 and all(line_count(e['标题'], 5) == 1 for e in entries))
        action = ' data-composition="closing"' if roomy else ' data-composition="closing-compact"'
    return (
        f'<div class="adaptive-page point-summary-page"{action}>{head(row)}'
        f'<div class="adaptive-main point-summary-main">'
        f'<ul class="point-summary-row" data-count="{len(entries)}">{"".join(points)}</ul>'
        f'{footer_markup}</div></div>'
    )
