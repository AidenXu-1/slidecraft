"""Content fields and layout for the numbered list."""
from html import escape
import re


LAYOUTS = {
    'deliverable-list': ('成果清单', '用编号清单排成果、讲解要点或操作步骤'),
}

LAYOUT_RULES = {
    'deliverable-list': '左侧是主标题和总说明，右侧同列编号和细线组织最多五项成果。',
}

MOTION_LABELS = {
    'deliverable-list': ('标题组先轻抬淡入，成果清单稍后整组轻抬淡入', '两组各自小幅下移并淡出'),
}

MOTIONS = {
    'deliverable-list': [
        dict(selector='.result-intro', role='标题与说明'),
        dict(selector='.result-list', role='成果清单', delay=120),
    ],
}

EXAMPLES = {
    'deliverable-list': {
        '标题': '清单主题',
        '说明': '用一句话说明清单涵盖的范围。',
        '成果': [
            {'标题': '第一项成果', '说明': '说明第一项成果的内容'},
            {'标题': '第二项成果', '说明': '说明第二项成果的内容'},
            {'标题': '第三项成果', '说明': '说明第三项成果的内容'},
        ],
    },
}


def listed(row, field, minimum, maximum):
    entries = row.get(field)
    if not isinstance(entries, list) or not minimum <= len(entries) <= maximum:
        count = str(minimum) if minimum == maximum else f'{minimum}～{maximum}'
        raise ValueError(f'{field}填写 {count} 项')
    return entries


def line_pair(entry, label, words, prose):
    from course_pages import balance_attr, phrase_lines

    if not isinstance(entry, dict):
        raise ValueError(f'{label}填写标题和说明')
    title = words(entry.get('标题'), f'{label}标题', required=False)
    text = phrase_lines(title, 23) if prose else escape(title)
    heading = f'<h2 data-measure>{text}</h2>' if title else ''
    notes = [words(entry[key], key) for key in ('说明','例子') if entry.get(key)]
    detail = ''.join(f'<p data-measure{balance_attr(note, 34)}>{escape(note)}</p>' for note in notes)
    if not heading and not detail:
        raise ValueError(f'{label}需要文字')
    return heading + detail


def list_heading(title):
    lines = title.splitlines()
    if len(lines) == 2:
        return f'{escape(lines[0])}<br><span>{escape(lines[1])}</span>'
    # The 580px title column holds five full-width characters at 112px.
    # Use a clear phrase boundary only when both lines fit. An automatic
    # break must not introduce the accent color of a hand-set second line.
    if re.fullmatch(r'[\u3400-\u9fff，：、]{6,10}', title):
        for marks in ('，：、', '的'):
            cuts = [i for i in range(2, 6) if 2 <= len(title) - i <= 5
                    and title[i-1] in marks and title[i] not in '，：、'
                    and title[i-2:i] != '目的']
            if cuts:
                split = min(cuts, key=lambda i: abs(len(title) - 2*i))
                return escape(title[:split]) + '<br>' + escape(title[split:])
    return '<br>'.join(map(escape, lines))


def list_title_layout(row, title):
    from course_pages import text_units

    heading = list_heading(title)
    columns = title_style = ''
    # Keep the list readable when an unbroken heading needs extra space.
    if '<br>' not in heading and not row.get('手写尾题') and not row.get('标题字形'):
        units = text_units(title)
        if 5 < units <= 9 and re.fullmatch(r'[\u3400-\u9fff]+', title) and all(
            text_units(line) <= (20 if key == '标题' else 29)
            for item in row['成果'] for key in ('标题', '说明', '例子')
            for line in item.get(key, '').splitlines()
        ):
            columns = ' style="grid-template-columns:750px minmax(0,1fr);gap:85px"'
            title_style = ' style="font-size:82px"'
        elif re.fullmatch(r'[\u3400-\u9fff]{8,12}', title):
            # At 94px the 580px column fits six characters on either line.
            splits = [i for i in range(2, 7) if 2 <= len(title)-i <= 6
                      and title[i-1] == '的' and title[i-2] != '目']
            if splits:
                cut = min(splits, key=lambda i: abs(len(title) - 2*i))
                heading = escape(title[:cut]) + '<br>' + escape(title[cut:])
                title_style = ' style="font-size:94px;line-height:1.24;letter-spacing:-.015em"'
        elif ' ' in title and 5 < units <= 15:
            if units > 10:
                columns = ' style="grid-template-columns:660px minmax(0,1fr);gap:74px"'
                title_style = ' style="font-size:82px;text-wrap:balance"'
            else:
                title_style = ' style="font-size:89px;text-wrap:balance"'
                prefix, _, suffix = title.rpartition(' ')
                if (re.fullmatch(r'[\u3400-\u9fff]{2,6}', suffix) and prefix[-1:].isascii()
                        and text_units(prefix) <= 6):
                    heading = escape(prefix) + '<br>' + escape(suffix)
    return heading, columns, title_style


def deliverables(row, title, words):
    from course_pages import line_count, text_units

    heading, columns, title_style = list_title_layout(row, title)
    entries = listed(row, '成果', 1, 5)
    prose = (all(e.get('标题') and not e.get('说明') and not e.get('例子') for e in entries)
             and any(text_units(e['标题']) > 23 for e in entries)
             and sum(86 + 58 * line_count(e['标题'], 22) for e in entries) <= 850)
    if prose:
        columns += ' data-composition="prose"'
    description = escape(words(row.get('说明'), '说明', required=False))
    lead = f'<p class="result-description" data-measure>{description}</p>' if description else ''
    source = escape(words(row.get('出处'), '出处', required=False))
    if source:
        lead += f'<p class="result-description" data-measure>出处　<span class="result-source">{source}</span></p>'
    foot = escape(words(row.get('页尾'), '页尾', required=False))
    footnote = f'<p class="result-foot" data-measure>{foot}</p>' if foot else ''
    start = row.get('起始序号', 1)
    focus = row.get('重点步骤')
    items = ''.join(
        f'<li class="{"result-focus" if index == focus else ""}"><span class="result-index">{start+index-1:02d}</span>'
        f'<div>{line_pair(item, f"第 {index} 项成果", words, prose)}</div></li>'
        for index, item in enumerate(entries, 1)
    )
    return (
        f'<div class="result-composition"{columns}><header class="result-intro">'
        f'<h1 data-measure{title_style}>{heading}</h1>{lead}{footnote}'
        f'</header><ol class="result-list">{items}</ol></div>'
    )
