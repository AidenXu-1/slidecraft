"""Editorial compositions for the paper stage."""
from decimal import Decimal, InvalidOperation
from html import escape
import re

from course_pages import line_count, phrase_lines, step, text_units, words, wrap_page
import flow_diagram as flow


def balanced_groups(items, maximum):
    groups = (len(items) + maximum - 1) // maximum
    size, extra = divmod(len(items), groups)
    start = 0
    for index in range(groups):
        end = start + size + (index < extra)
        yield start, items[start:end]
        start = end


def directory_pages(row):
    values = row.get('目录')
    offset = row.get('起始章号', 1)
    if not isinstance(values, list) or not values:
        raise ValueError('目录至少需要一个章节')
    if type(offset) is not int or offset<1:
        raise ValueError('起始章号填写正整数')
    cards = []
    dense = False
    for value in values:
        card = {'标题':value} if isinstance(value,str) else dict(value) if isinstance(value,dict) else {}
        card.pop('重点', None)
        if set(card) - {'标题','说明','要点','起页','止页'}:
            raise ValueError('目录可填写章名、说明、要点和跳转页')
        card['标题'] = words(card.get('标题'), '章名')
        if '说明' in card:
            card['说明'] = words(card['说明'], '章节说明', required=False)
        notes = card.get('要点', [])
        if not isinstance(notes,list):
            raise ValueError('目录要点按条目填写')
        if '要点' in card:
            card['要点'] = [words(note, '目录要点') for note in notes]
        height = (52*line_count(card['标题'],12) + 38*line_count(card.get('说明',''),21) +
                  sum(38*line_count(note,21) for note in notes))
        if height > 490:
            raise ValueError('章节说明超出横签空间，请把详细讲解放到对应章节')
        dense |= height > 220
        cards.append(card)
    for start,chunk in balanced_groups(cards, 2 if dense else 4):
        page = dict(row,目录=chunk)
        if start or offset!=1:
            page['起始章号'] = offset+start
        yield page


def directory_body(row, page_ids, page_number):
    strips = []
    for index,card in enumerate(row['目录'],row.get('起始章号',1)):
        title = escape(card['标题'])
        notes = [card.get('说明'), *card.get('要点',[])]
        details = ''.join(f'<p data-measure>{escape(note)}</p>' for note in notes if note)
        content = (f'<div class="directory-copy"><h2 data-measure>{title}</h2>{details}</div>'
                   f'<span class="directory-number">{index:02d}</span>')
        first = card.get('起页')
        last = card.get('止页',first)
        if first is None and last is None:
            strips.append(f'<div class="directory-strip">{content}</div>')
            continue
        if first not in page_ids or last not in page_ids:
            raise ValueError(f'「{card["标题"]}」需指向存在的起页和止页')
        start, end = page_ids.index(first)+1, page_ids.index(last)+1
        if start>end or start==page_number:
            raise ValueError(f'「{card["标题"]}」需指向另一页，起页在止页之前')
        location = f'第 {start} 页' if start==end else f'第 {start} 至 {end} 页'
        strips.append(f'<a class="directory-strip" href="#slide-{first}" data-jump-page="{start}" '
                      f'aria-label="{title}，{location}">{content}</a>')
    return '<div class="adaptive-main directory-grid">' + ''.join(strips) + '</div>'


def phase_body(row):
    stages = row['阶段']
    count = len(stages)
    coordinates = [((i+.5)*1000/count, 132-87*i/max(1,count-1)) for i in range(count)]
    x,y = coordinates[0]
    track = ''
    if count>1:
        path = [f'M {x:.2f} {y:.2f}']
        for next_x,next_y in coordinates[1:]:
            mid = (x+next_x)/2
            path.append(f'C {mid:.2f} {y:.2f} {mid:.2f} {next_y:.2f} {next_x:.2f} {next_y:.2f}')
            x,y = next_x,next_y
        track = ('<svg class="roadmap-track" viewBox="0 0 1000 172" preserveAspectRatio="none" '
                 'aria-hidden="true"><path d="'+' '.join(path)+'" vector-effect="non-scaling-stroke"/></svg>')
    items = []
    for i,(entry,(_,y)) in enumerate(zip(stages,coordinates)):
        focus = ' is-key' if row.get('重点阶段')==i+1 else ''
        notes = ''.join(f'<p data-measure>{escape(entry[key])}</p>'
                        for key in ('说明','例子') if entry.get(key))
        items.append(f'<article class="roadmap-stage{focus}" style="--offset:{y-28:.2f}px">'
                     f'<span class="roadmap-node">{row["起始序号"]+i:02d}</span>'
                     f'<h2 data-measure>{escape(entry["标题"])}</h2>{notes}</article>')
    return (f'<div class="adaptive-main roadmap-board" style="--stage-count:{count}">{track}'
            '<div class="roadmap-stages">' + ''.join(items) + '</div></div>')


def records(row, field, allowed):
    values = row.get(field)
    if not isinstance(values, list) or not values:
        raise ValueError(f'{field}至少需要一项')
    for item in values:
        if not isinstance(item, dict) or set(item) - allowed:
            raise ValueError(f'{field}每项可填写' + '、'.join(sorted(allowed)))
    return values


def quote_fragments(text, width, max_lines):
    # Cut at a sentence or phrase boundary when possible. Keep the actual text.
    while line_count(text, width) > max_lines:
        low, high = 1, len(text)
        while low < high:
            middle = (low + high + 1) // 2
            if line_count(text[:middle], width) <= max_lines:
                low = middle
            else:
                high = middle - 1
        candidates = [m.end() for m in re.finditer(r'[。！？；，、.!?;,\s]', text[:low])
                      if m.end() >= low * .55]
        stop = candidates[-1] if candidates else low
        yield text[:stop]
        text = text[stop:]
    if text:
        yield text


def quote_pages(row):
    quotes = records(row, '引语', {'原话', '出处'})
    lead_height = 102 if row.get('英文副题') else line_count(row.get('说明',''),47)*49
    available = 820 - line_count(row.get('标题',''),20)*100 - lead_height
    pending = None
    for item in quotes:
        text = item.get('原话')
        if not isinstance(text,str) or not text.strip():
            raise ValueError('每段引语需要原话')
        source = words(item.get('出处'), '引语出处', required=False)
        single_lines = int((available-120-line_count(source,39)*42)/78)
        if single_lines < 1:
            raise ValueError('请将较长的标题、引言或出处分开排版，为原话留出空间')
        compact = line_count(text,14)*76 + line_count(source,23)*42 <= min(available-110,415)
        entry = dict(item)
        if pending and compact:
            yield dict(row,引语=[pending,entry])
            pending = None
        elif compact:
            pending = entry
        else:
            if pending:
                yield dict(row,引语=[pending])
                pending = None
            for segment in quote_fragments(text,22,single_lines):
                yield dict(row,引语=[dict(entry,原话=segment)])
    if pending:
        yield dict(row,引语=[pending])


def quote_body(row):
    figures = []
    paired = row.get('图文样式') == '引语对读' and len(row['引语']) == 2
    for entry in row['引语']:
        original = phrase_lines(entry['原话'], 15) if paired else escape(entry['原话'])
        source = escape(entry.get('出处','') or '')
        credit = f'<figcaption>{source}</figcaption>' if source else ''
        figures.append('<figure><span class="quotation-mark quote-open" aria-hidden="true">“</span>'
                       f'<blockquote data-measure>{original}</blockquote>'
                       '<span class="quotation-mark quote-close" aria-hidden="true">”</span>'
                       f'{credit}</figure>')
    return f'<div class="adaptive-main quote-reading" data-count="{len(figures)}">' + ''.join(figures) + '</div>'


def percentage(value):
    if type(value) not in (str, int, float):
        raise ValueError('百分比需要一个明确的数字，例如 62.5%')
    raw = str(value)
    if isinstance(value, str):
        match = re.fullmatch(r'([+-]?(?:\d+(?:\.\d+)?|\.\d+))\s*[%％]?', value.strip())
        if not match:
            raise ValueError('百分比请填写原始数值或带百分号的数字')
        raw = match[1]
    try:
        number = Decimal(raw)
    except InvalidOperation as error:
        raise ValueError('百分比需要有效数字') from error
    if not number.is_finite():
        raise ValueError('百分比需要有限数字')
    return number, raw if isinstance(value, str) else format(number, 'f')


def ratio_page(row):
    metrics = records(row, '比例指标', {'名称', '百分比', '口径'})
    focus = words(row.get('重点指标'), '重点指标', required=False)
    names, values, bases = [], [], []
    fits = len(metrics) <= 4 and row.get('关系') not in ('查值', '排名', '精确比较', '趋势', '构成')
    for metric in metrics:
        name = words(metric.get('名称'), '指标名称')
        number, label = percentage(metric.get('百分比'))
        basis = words(metric.get('口径'), '指标口径', required=False)
        names.append(name)
        values.append(label + '%')
        bases.append(basis)
        fits = (fits and 0 <= number <= 100 and len(label) <= 5 and
                text_units(name) <= 15 and text_units(basis) <= 35 and
                line_count(name, 9) <= 2 and line_count(basis, 15) <= 3)
    if focus and names.count(focus) != 1:
        raise ValueError('重点指标应与一个完整的指标名称匹配')
    if fits:
        result = dict(row, 比例指标=[dict(metric, 名称=name) for metric, name in zip(metrics, names)])
        if focus:
            result['重点指标'] = focus
        return result
    page = {k:v for k,v in row.items() if k not in ('比例指标','重点指标')}
    if focus:
        page['说明'] = '\n'.join(filter(None,[row.get('说明'),f'本页关注{focus}。']))
    headers = ['指标','百分比']
    data = [list(item) for item in zip(names,values)]
    if any(bases):
        headers.append('口径')
        for record,basis in zip(data,bases):
            record.append(basis)
    return dict(page,版式='data-table',关系='查值',表头=headers,行=data)


def ratio_body(row):
    figures = []
    for metric in row['比例指标']:
        number, label = percentage(metric['百分比'])
        name = escape(metric['名称'])
        basis = escape(metric.get('口径','') or '')
        detail = f'<p>{basis}</p>' if basis else ''
        key = ' is-key' if metric['名称']==row.get('重点指标') else ''
        figures.append(f'<figure class="ratio-item{key}"><div class="ratio-disc" style="--portion:{number:f}%">'
                       f'<span class="ratio-value" data-measure>{escape(label)}<small>%</small></span></div>'
                       f'<figcaption><strong>{name}</strong>{detail}</figcaption></figure>')
    return f'<div class="adaptive-main ratio-row" data-count="{len(figures)}">' + ''.join(figures) + '</div>'


def milestone_pages(row):
    style = row.get('里程碑样式')
    if style not in (None, '卡片'):
        raise ValueError('里程碑样式可填写「卡片」')
    timed = row.get('节点类型') == '时长'
    if timed and style:
        raise ValueError('计时步骤使用简洁时间轴，请省去「里程碑样式」')
    fields = {'时间', '事件', '成果'}
    if style:
        fields.add('补充')
    items = records(row, '里程碑', fields)
    focus = row.get('重点节点')
    if focus is not None and (type(focus) is not int or not 1 <= focus <= len(items)):
        raise ValueError('重点节点应填写实际节点的序号')
    fits = True
    if style:
        title = words(row.get('标题'), '标题')
        lead = words(row.get('说明'), '说明', required=False)
        extra_heading = 60 * max(0, line_count(title, 13) - 1) + 22 * line_count(lead, 42)
        card_space = 270 - extra_heading
    for item in items:
        date = words(item.get('时间'), '节点时间')
        event = words(item.get('事件'), '节点事件')
        result = words(item.get('成果'), '节点成果', required=False)
        fits = (fits and text_units(date) <= 14 and text_units(event) <= 18 and
                text_units(result) <= 35 and line_count(event, 9) <= 2 and line_count(result, 12) <= 3)
        if style:
            detail = words(item.get('补充'), '节点补充', required=False)
            card_height = 60 + 35 * line_count(event, 9) + 64 * line_count(result, 4.7) + 30 * line_count(detail, 12)
            fits = fits and card_height <= card_space
    if not fits:
        entries = []
        for item in items:
            entry = {'标题': item['时间'], '说明': item['事件']}
            supporting_text = [item[key] for key in ('成果', '补充') if item.get(key)]
            if supporting_text:
                entry['例子'] = '\n'.join(supporting_text)
            entries.append(entry)
        # Each original label is already preserved as the list item's title.
        omitted = {'里程碑', '重点节点', '里程碑样式', '节点类型'}
        fallback = {k:v for k,v in row.items() if k not in omitted}
        if focus is not None:
            fallback['重点步骤'] = focus
        yield dict(fallback, 版式='deliverable-list', 成果=entries)
        return
    for start,chunk in balanced_groups(items,4):
        result = dict(row, 里程碑=chunk)
        result.pop('重点节点', None)
        if focus and start < focus <= start+len(chunk):
            result['重点节点'] = focus - start
        yield result


def numbered_steps(row, number, title, intro):
    items = row['里程碑']
    # Keep authored date labels and any accompanying evidence on the timeline.
    labels = [re.fullmatch(r'(?:第\s*)?([0-9]+)(?:\s*(?:步|阶段))?', item['时间'].strip())
              for item in items]
    if not all(labels) or any(item.get('成果') for item in items):
        return None
    digits = [match[1].zfill(2) for match in labels]
    stride = min(600, 1700 / len(items))
    width = stride - 48
    lines = [flow.split(item['事件'].strip(), width, 44) for item in items]
    label_size = min(54, int(width / max(flow.units(s) for group in lines for s in group)))
    number_size = min(206, 412 // max(map(len, digits)))
    parts = []
    for i, (item, digit, group) in enumerate(zip(items, digits, lines)):
        x = 960 + (i - (len(items) - 1) / 2) * stride
        link = flow.arrow(f'M{x-stride+131} 559 H{x-131}', x-131, 559, scale=1.08) if i else ''
        action = link + flow.hit(x-width/2, 433, width, 333 + (len(group)-1)*80)
        action += flow.text(digit, x, 559 + round(number_size*.33), 'number', size=number_size)
        action += ''.join(flow.text(s, x, 736 + j*80, size=label_size) for j, s in enumerate(group))
        parts.append(flow.action(f'{item["时间"]}，{item["事件"]}', i+1 == row.get('重点节点', 1), action))
    lead = f'<p data-measure>{escape(intro)}</p>' if intro else ''
    heading = f'<header class="adaptive-head"><h1 data-measure>{escape(title)}</h1>{lead}</header>'
    body = flow.frame('steps', heading, ''.join(parts), '顺序步骤')
    groups = [step('.adaptive-head', '标题', duration=400, exit_kind='fade'),
              step('.adaptive-main', '编号与动作', delay=90, exit_kind='fade')]
    return wrap_page('project-milestones', title, row['标识'], number, body, {}, groups,
                     ('标题先出现，编号和动作整组进入', '标题和步骤淡出'))


def milestones(row,number,motion):
    title = words(row.get('标题'),'标题')
    intro = words(row.get('说明'),'说明',required=False)
    if row.get('节点类型') == '序号' and not row.get('里程碑样式'):
        result = numbered_steps(row, number, title, intro)
        if result:
            return result
    lead = f'<p>{escape(intro)}</p>' if intro else ''
    label_tag = 'span' if row.get('节点类型') == '序号' else 'time'
    timed = row.get('节点类型') == '时长'
    items = []
    for i,item in enumerate(row['里程碑'],1):
        key = ' is-key' if i==row.get('重点节点') else ''
        value = escape(item.get('成果','') or '')
        result = f'<p class="milestone-value">{value}</p>' if value else ''
        detail = escape(item.get('补充','') or '')
        note = f'<p class="milestone-detail">{detail}</p>' if detail else ''
        when = escape(item['时间'])
        marker = f'<{label_tag} class="milestone-date">{when}</{label_tag}>'
        duration = ''
        if timed:
            duration = f'<p class="milestone-date milestone-value">{when}</p>'
            marker = ''
        items.append(f'<article class="milestone-item{key}"><div class="milestone-card">'
                     f'<p>{escape(item["事件"])}</p>{duration}{result}{note}</div>'
                     f'<span class="milestone-dot" aria-hidden="true"></span>{marker}</article>')
    body=(f'<header class="sample-head"><h1>{escape(title)}</h1>{lead}</header>'
          f'<div class="milestone-board" style="--node-count:{len(items)}">'
          '<div class="milestone-axis" aria-hidden="true"></div><div class="milestone-items">'+''.join(items)+'</div></div>')
    section, page, plan = wrap_page('project-milestones',title,row['标识'],number,body,{},motion['steps'],
                                    (motion['entrance'],motion['exit']))
    if row.get('里程碑样式') == '卡片':
        section = section.replace('class="slide white project-milestones',
                                  'class="slide white project-milestones milestone-cards', 1)
    return section, page, plan
