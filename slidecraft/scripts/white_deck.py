#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the selected white layouts from one retained course brief."""
from copy import deepcopy
from dataclasses import dataclass, field
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import warnings

import course_pages
import adaptive_pages
import editorial_pages
import interactive_pages
import outline
import structure_pages
from legacy_shapes import CATALOG, SCENE_CATALOG, field_key, primary_slot

SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = SKILL_ROOT / 'assets/templates/pure-white.html.tmpl'
STYLE_ID = 'pure-white'
SHORTCUTS = {
    '语义封面': 'semantic-title-card', '三条观点': 'three-reasons',
    '四问': 'four-questions', '大图说明': 'profile-example',
    '展板便签': 'reading-methods', '书本要点': 'notes-to-book',
    '数据周报': 'role-report',
}
SECTIONS = re.compile(r'<section class="slide .*?</section>', re.S)
VOID = {'img', 'br', 'hr', 'input', 'source', 'meta', 'link'}
MATERIAL_LAYOUTS = {'reading-methods', 'notes-to-book'}
LEGACY_CORNER_FIELDS = {
    'reference-result': {'text-01', 'text-03'},
    'scene-gallery': {'text-03', 'text-06', 'text-09', 'text-12'},
    'role-editorial': {'context'},
    'role-report': {'context'},
}
FOUR_FRAME_RULE = '四个同高相纸框可放图片或视频，也可混排。每格保留自己的短标签和签注，视频可在框内点播。'
TITLE_WIDTHS = {
    'semantic-title-card':8, 'three-reasons':9, 'four-questions':9,
    'tools':9, 'homepage-check':9, 'profile-example':8,
    'reading-methods':15, 'notes-to-book':10, 'role-report':9, 'progress-curve':11,
}


def catalog():
    return json.loads(CATALOG.read_text(encoding='utf-8'))['layouts']


def all_layouts():
    layouts = catalog()
    course_numbers = {'chapter-break':30, 'video-playlist':31, 'manuscript-quote':33,
                      'english-signoff':36, 'deliverable-list':37}
    for key, (name, use) in course_pages.LAYOUTS.items():
        layouts.append(dict(id=key, name=name, useWhen=use, examplePage=course_numbers[key], chapterName='课堂专题'))
    # Keep saved numeric shortcuts stable when a layout is retired or redesigned.
    numbers = {'screen-gallery':21, 'media-panel':41, 'data-table':42, 'data-chart':43,
               'quote-pair':45, 'ratio-indicators':46, 'chapter-tabs':47, 'phase-roadmap':48,
               'point-summary':49, 'relationship-diagram':50}
    for key, (name,use) in adaptive_pages.LAYOUTS.items():
        layouts.append(dict(id=key,name=name,useWhen=use,examplePage=numbers[key],chapterName='通用结构',
                            rules=adaptive_pages.RULES[key]))
    for number, key in enumerate(outline.INTERACTIVE_FIELDS, 51):
        name, use = interactive_pages.LAYOUTS[key]
        layouts.append(dict(id=key, name=name, useWhen=use, examplePage=number,
                            chapterName='互动讲解', rules=interactive_pages.RULES[key]))
    return sorted(layouts, key=lambda style: style['examplePage'])


def public_layouts():
    layouts = {row['id']: row for row in all_layouts()}
    scenes = json.loads(SCENE_CATALOG.read_text(encoding='utf-8'))
    uses = {}
    for scene in scenes:
        for layout_id in scene['版式']:
            if layout_id not in layouts:
                raise ValueError(f'「{scene["场景"]}」引用了未知版式「{layout_id}」')
            uses.setdefault(layout_id, []).append(scene['场景'])
    return [dict(layouts[layout_id], scenes=labels,
                 name='纵向清单' if layout_id == 'deliverable-list' else layouts[layout_id]['name'])
            for layout_id, labels in uses.items()]


def get_layout(key, layouts):
    key = str(key)
    legacy_names = {'三张界面':'screen-gallery', '真实书本与知识点':'notes-to-book', '纵向清单':'deliverable-list'}
    alias = legacy_names.get(key, SHORTCUTS.get(key, key))
    for row in layouts:
        if alias in (row['id'], row['name']) or (key.isdecimal() and int(key) == row['examplePage']):
            return row
    raise ValueError(f'没有找到版式「{key}」，用 --list 查看常用版式')


def fixed_text(layout, slot):
    # DAY labels are the fixed nine-step time axis and anchor the staged entry.
    return layout == 'progress-curve' and re.fullmatch(r'DAY \d+', slot['value'])


@dataclass
class Element:
    tag: str
    attrs: dict
    start: int
    inner: int
    close: int = 0
    end: int = 0
    children: list = field(default_factory=list)

    def walk(self):
        for node in self.children:
            yield node
            yield from node.walk()


class Section(HTMLParser):
    """Resolve the few selectors already used by the approved page fragments."""
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.offsets = [0] + [m.end() for m in re.finditer('\n', source)]
        self.root = Element('', {}, 0, 0)
        self.stack = [self.root]
        self.feed(source)
        self.close()
        self.root = self.root.children[0]

    def handle_starttag(self, tag, attrs):
        row, col = self.getpos()
        start = self.offsets[row - 1] + col
        node = Element(tag, dict(attrs), start, start + len(self.get_starttag_text()))
        node.end = node.inner
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        row, col = self.getpos()
        node = self.stack.pop()
        if node.tag != tag:
            raise ValueError('样例标签不匹配：' + tag)
        node.close = self.offsets[row - 1] + col
        node.end = node.close + len(tag) + 3

    def select(self, selector):
        if selector.startswith(':scope > '):
            node = self.root
            for step in selector.split(' > ')[1:]:
                m = re.fullmatch(r'([a-z0-9]+):nth-child\((\d+)\)', step)
                if not m or int(m[2]) > len(node.children):
                    raise ValueError('样例文字位已变：' + selector)
                node = node.children[int(m[2]) - 1]
                if node.tag != m[1]:
                    raise ValueError('样例文字位已变：' + selector)
            return node
        nodes = [self.root]
        for token in selector.split(' ', 1):
            attr = re.fullmatch(r'\[([\w-]+)="([^"]+)"\]', token)
            if attr:
                match = lambda e: e.attrs.get(attr[1]) == attr[2]
            elif token.startswith('.'):
                match = lambda e: token[1:] in (e.attrs.get('class') or '').split()
            else:
                match = lambda e: token == e.tag
            nodes = [c for n in nodes for c in n.walk() if match(c)]
        if len(nodes) != 1:
            raise ValueError('样例位置不唯一或找不到：' + selector)
        return nodes[0]


def units(s):
    return course_pages.text_units(s)


class LayoutWarning(UserWarning):
    pass


def string(value, label, width, lines=1):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'填写{label}')
    value = value.strip()
    if course_pages.line_count(value, width) > lines:
        warnings.warn(f'{label}请检查实际断行（该版式起点为每行约 {width} 字、{lines} 行）',
                      LayoutWarning)
    return value


def exact_items(value, label, low, high):
    if not isinstance(value, list) or not low <= len(value) <= high:
        expected = str(low) if low == high else f'{low}～{high}'
        raise ValueError(f'{label}需要 {expected} 项')
    return value


def plan(row):
    name = row['版式']
    # Limits are conservative starting points; actual line wrapping is still checked in Chrome.
    title = string(row.get('标题'), '标题', {
        '语义封面': course_pages.SEMANTIC_COVER_TITLE_WIDTH if row.get('场景') == '封面标题' else 8,
        '三条观点': 9, '四问': 9, '大图说明': 8,
        '展板便签': 15, '书本要点': 10, '数据周报': 9,
    }[name], 2 if name == '书本要点' else 1)
    values, extra = [title], {}
    image = row.get('图片')
    if name == '语义封面':
        subtitle = row.get('英文副题', row.get('英文短句'))
        if '英文副题' in row and row.get('英文短句') not in (None, subtitle):
            raise ValueError('英文副题与英文短句填法重复，请保留同一个题签')
        values.append('' if subtitle in (None, '') else course_pages.short_script(subtitle, '封面题签'))
        accent = row.get('主题色', '#A3313C')
        if not isinstance(accent, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', accent):
            raise ValueError('主题色需要六位颜色，例如 #A3313C')
        extra['illustration'] = {'accentColor': accent}
    elif name == '三条观点':
        values += [string(x, '观点', 7) for x in exact_items(row.get('观点'), '观点', 3, 3)]
    elif name == '四问':
        for x in exact_items(row.get('问答'), '问答', 4, 4):
            values += [string(x.get('问'), '问题', 5), string(x.get('答'), '回答', 9)]
    elif name == '大图说明':
        values.append(string(row.get('图注'), '图注', 32))
    elif name in ('展板便签', '书本要点'):
        is_board = name == '展板便签'
        if not is_board:
            values += [string(row.get('封面字'), '书名', 8, 2), string(row.get('封面小字'), '书本副标题', 13, 2)]
        label = '便签' if is_board else '要点'
        items = []
        for i, x in enumerate(exact_items(row.get(label), label, 1, 7 if is_board else 5), 1):
            item = dict(id=str(i), title=string(x.get('标题'), f'{label}标题', 8 if is_board else 18),
                        body=string(x.get('说明'), f'{label}说明', 16 if is_board else 34, 2))
            if is_board and x.get('强调'):
                item['emphasis'] = True
            if not is_board and x.get('补充'):
                item['meta'] = string(x['补充'], '要点补充', 19)
            items.append(item)
        extra['pinboard' if is_board else 'knowledge'] = {'notes' if is_board else 'items': items}
    elif name == '数据周报':
        values = {
            'metric-actual': '销售额', 'metric-attainment': '目标达成',
            'metric-sales': '销量', 'metric-customers': '新增客户',
            'role': string(row.get('角色'), '角色', 5), 'title': title,
            'report-title': string(row.get('报表名称'), '报表名称', 12),
            'comparison': '销售额与目标（元）', 'composition': '销量构成（件）',
        }
        data = row.get('数据', {})
        for k in ['目标', '实际', '新增客户']:
            if type(data.get(k)) is not int or not 0 <= data[k] < 10000000 or (k == '目标' and data[k] == 0):
                raise ValueError(f'检查{k}：需要合理的非负整数，目标须大于零')
        categories = []
        for x in exact_items(data.get('品类'), '品类', 1, 3):
            if type(x.get('件数')) is not int or not 0 <= x['件数'] < 1000000:
                raise ValueError('件数需要非负整数')
            categories.append(dict(label=string(x.get('名称'), '品类名称', 7), count=x['件数']))
        extra['reportData'] = dict(period=string(data.get('时段'), '时段', 18), target=data['目标'],
                                   actual=data['实际'], newCustomers=data['新增客户'], categories=categories)
    if name in ('语义封面', '大图说明', '数据周报') and not image:
        raise ValueError('填写当前主题的图片路径')
    return title, values, image, extra


def generic_plan(row, seed):
    layout = seed['layout']
    themed_cover = layout == 'semantic-title-card' and row.get('场景') == '封面标题'
    title_width = course_pages.SEMANTIC_COVER_TITLE_WIDTH if themed_cover else TITLE_WIDTHS.get(layout,22)
    title = string(row.get('标题'), '标题', title_width, 2)
    fields = row.get('文字', {})
    if not isinstance(fields, dict):
        raise ValueError('文字应按字段名称填写，请先用 --inspect 查看')
    if layout == 'semantic-title-card' and '英文副题' in row:
        script = course_pages.short_script(row['英文副题'], '英文副题')
        if fields.get('text-02') not in (None, script):
            raise ValueError('封面题签须与英文副题一致，详细说明请放在导入页')
        fields = dict(fields, **{'text-02': script})
    primary = primary_slot(seed)
    values = {}
    for slot in seed['textSlots']:
        key = field_key(slot)
        if fixed_text(layout, slot):
            values[key] = slot['value']
        elif slot == primary:
            values[key] = string(title, '标题', title_width, slot['limits']['maxLines'])
        elif layout == 'semantic-title-card' and key == 'text-02' and fields.get(key) in (None, ''):
            values[key] = ''
        else:
            width = max(100, round(units(slot['value']))+8)
            values[key] = string(fields.get(key), f'文字「{key}」', width, slot['limits']['maxLines'])
    unknown_fields = set(fields).difference(values, LEGACY_CORNER_FIELDS.get(layout, ()))
    if unknown_fields:
        raise ValueError('有未知文字字段：' + '、'.join(sorted(unknown_fields)))
    asset_field = '素材' if layout == 'scene-gallery' and '素材' in row else '图片'
    images = row.get(asset_field, {})
    if not isinstance(images, dict):
        raise ValueError('图片按位置填写，例如 {"media-01": {"文件": "素材/照片.png", "说明": "人物照片"}}')
    expected = {field_key(s) for s in seed['assetSlots']}
    if set(images) - expected:
        raise ValueError('有未知图片位置：' + '、'.join(sorted(set(images) - expected)))
    extra = {}
    # Use the same structured inputs for both the shorthand and the full style.
    if layout in MATERIAL_LAYOUTS or layout in ('semantic-title-card', 'role-report'):
        shortcut = next(k for k, v in SHORTCUTS.items() if v == layout)
        helper = dict(row, 版式=shortcut)
        if layout == 'semantic-title-card':
            helper.update(英文短句=values[field_key(seed['textSlots'][1])], 图片='provided-by-image-map')
        if layout == 'notes-to-book':
            helper.update(封面字=values['book-title'], 封面小字=values['book-subtitle'])
        if layout == 'role-report':
            helper.update(角色=values['role'], 报表名称=values['report-title'], 图片='provided-by-image-map')
        _, _, _, extra = plan(helper)
    return title, values, images, extra


def js(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')


def put_span(source, edits):
    for start, end, result in sorted(edits, reverse=True):
        source = source[:start] + result + source[end:]
    return source


def new_page(source, seed, request, number, base, files, output_layout):
    layout = seed['layout']
    asset_field = '素材' if layout == 'scene-gallery' and '素材' in request else '图片'
    if request['版式'] in SHORTCUTS and '文字' not in request:
        title, values, image, extra = plan(request)
        images = {field_key(seed['assetSlots'][0]): {'文件': image, '说明': request.get('图片说明', title)}} if image else {}
    else:
        title, values, images, extra = generic_plan(request, seed)
    text_slots = seed['textSlots']
    if layout == 'demo-explanation':
        label_role = request.get('短词用途', '题记')
        if label_role not in ('题记', '界面名称'):
            raise ValueError('短词用途填写「题记」或「界面名称」')
        if label_role == '界面名称':
            source = source.replace('<h2 class="script-en">', '<h2 class="feature-name">')
            text_slots = [dict(slot, fontRole='heading') if slot['fontRole'] == 'art' else slot
                          for slot in text_slots]
    tree = Section(source)
    edits, page = [], dict(layout=output_layout, number=number, title=title, textSlots=[], assetSlots=[], **extra)
    if layout == 'research-evidence':
        rows = tree.select('tbody').children
        matches = [row for index, row in enumerate(rows, 1)
                   if values[f'row-{index}-0'] == values['benchmark']]
        if len(matches) == 1:
            row = matches[0]
            edits.append((row.start, row.inner, '<tr class="is-key">'))
        else:
            warnings.warn('重点样本须与表中一行的样本名唯一对应，本页已省略行强调', LayoutWarning)
    if layout == 'semantic-title-card' and request.get('场景') == '封面标题':
        if units(title) > 7:
            heading = tree.select('.semantic-keyword')
            size = 124 if units(title) > 9 else 138
            open_tag = source[heading.start:heading.inner - 1] + f' style="font-size:{size}px">'
            edits.append((heading.start, heading.inner, open_tag))
    if len(values) != len(text_slots):
        raise ValueError('样例的文字位数量改变，请检查调用对应关系')
    for i, s in enumerate(text_slots):
        key = field_key(s)
        value = values[key] if isinstance(values, dict) else values[i]
        if s['fontRole'] == 'art' and (value or layout != 'semantic-title-card'):
            value = course_pages.short_script(value, f'艺术字「{s["role"]}」')
        if value != s['value']:
            e = tree.select(s['selector'])
            edits.append((e.inner, e.close, '<br>'.join(escape(x) for x in value.split('\n'))))
            if layout == 'semantic-title-card' and key == 'text-02' and not value:
                edits.append((e.start, e.inner, source[e.start:e.inner - 1] + ' hidden>'))
        page['textSlots'].append(dict(s, key=f'p{number:02d}-{key}', value=value, defaultValue=value))
    if primary_slot(seed) is None:
        e = tree.select('h1')
        edits.append((e.inner,e.close,escape(title.replace('\n',' '))))
    for s in seed['assetSlots']:
        slot = deepcopy(s)
        key = field_key(s)
        slot['key'] = f'p{number:02d}-{key}'
        replacement = images.get(key)
        if replacement:
            if isinstance(replacement, str):
                replacement = {'文件':replacement}
            file = replacement.get('文件')
            is_video = layout == 'scene-gallery' and isinstance(file, str) and Path(file).suffix.lower() in course_pages.VIDEOS
            alt = replacement.get('说明', title)
            fit = replacement.get('适配', 'contain' if is_video else s['fit'])
            position = replacement.get('取景', s.get('position','50% 50%'))
            if not isinstance(alt, str) or not alt.strip():
                raise ValueError('图片说明请用非空文字')
            if fit not in ('contain','cover') or not isinstance(position, str) or not re.fullmatch(r'center|(?:\d{1,3}% ){1}\d{1,3}%', position):
                raise ValueError('适配填写 contain 或 cover，取景填写百分比，例如 50% 35%')
            e = tree.select(s['imageSelector'])
            if is_video:
                target = course_pages.local_asset(file, base, files, course_pages.VIDEOS, f'视频「{key}」')
                media = dict(replacement, 文件=target)
                poster = ''
                if replacement.get('封面'):
                    media['封面'] = course_pages.local_asset(replacement['封面'], base, files, course_pages.IMAGES,
                                                            f'视频「{key}」的封面')
                    poster = f' poster="{escape(media["封面"])}"'
                request[asset_field][key] = media
                video = (f'<video class="scene-video" src="{escape(target)}"{poster} controls playsinline preload="metadata" '
                         f'aria-label="{escape(alt)}" style="object-fit:{fit};object-position:{position}"></video>')
                edits.append((e.start, e.end, video))
                page['sceneVideos'] = True
                continue
            target = course_pages.local_asset(file, base, files, course_pages.IMAGES, f'图片「{key}」')
            if isinstance(request.get(asset_field), str):
                request[asset_field] = target
            else:
                request[asset_field][key] = dict(replacement, 文件=target)
            slot.update(alt=alt, original={'src':target},
                        replacement={'src':target, 'alt':alt, 'fit':fit, 'position':position})
            edits.append((e.start, e.end, f'<img src="{escape(target)}" alt="{escape(alt)}" data-fit="{fit}">'))
        else:
            if layout not in MATERIAL_LAYOUTS:
                raise ValueError(f'缺少图片「{key}」，请提供当前内容的图片')
            asset = s['original']['src']
            files[asset] = SKILL_ROOT / asset
        page['assetSlots'].append(slot)
    if page.get('pinboard'):
        paper = 'assets/custom/ivory-note-paper-v1.png'
        files[paper] = SKILL_ROOT / paper
    # The original book's list label included the sample title.
    if page.get('knowledge'):
        e = tree.select('.production-list')
        edits.append((e.start, e.inner, '<ol class="production-list" aria-label="知识要点">'))
    if layout == 'progress-curve':
        e = next(e for e in tree.root.walk() if e.tag=='title')
        edits.append((e.inner,e.close,escape(title.replace('\n',' '))))
    root = tree.root
    active = ' active' if number == 1 else ''
    hidden = 'false' if number == 1 else 'true'
    original_classes = ' '.join(c for c in root.attrs['class'].split() if c != 'active')
    if output_layout != layout:
        original_classes += ' ' + output_layout
    ident = request['标识']
    edits.append((root.start, root.inner, f'<section class="{original_classes}{active}" id="slide-{ident}" data-slide="{number}" data-layout="{output_layout}" aria-hidden="{hidden}" aria-label="第 {number} 页 {escape(title.replace(chr(10), " "))}">'))
    result = put_span(source, edits)
    if layout == 'progress-curve':
        # Reusing the curve must not reuse its SVG gradient, arrow, or accessible-title IDs.
        result = re.sub(r'\bnine-day-milestone-[\w-]+', lambda m: f'{ident}-{m[0]}', result)
    return result, page


def replace_once(source, pattern, value, flags=0):
    source, count = re.subn(pattern, lambda _: value, source, count=1, flags=flags)
    if count != 1:
        raise ValueError('样例入口结构已变，请核对版本：' + pattern)
    return source


def with_handwritten_title(section, suffix, layout):
    suffix = course_pages.short_script(suffix, '手写尾题')
    tree = Section(section)
    heading = tree.select('h1')
    if 'sr-only' in (heading.attrs.get('class') or '').split():
        raise ValueError('手写尾题需要与可见的主标题一起排版')
    if layout == 'manuscript-gallery':
        signature = f'<span class="manuscript-signature" lang="en">{escape(suffix)}</span>'
        return section[:heading.end] + signature + section[heading.end:]
    if layout in ('role-editorial', 'role-report'):
        name = tree.select('.role-name')
        note = f'<span class="title-writer-note role-name-note" lang="en">{escape(suffix)}</span>'
        group = f'<div class="role-name-group">{section[name.start:name.end]}{note}</div>'
        return section[:name.start] + group + section[name.end:]
    if layout == 'video-playlist' or (layout == 'data-chart' and 'chart-interactive' in section):
        note = f'<span class="title-writer-note" lang="en">{escape(suffix)}</span>'
        return section[:heading.end] + note + section[heading.end:]
    if layout == 'works-wall':
        note = f'<span class="title-writer-note" lang="en">{escape(suffix)}</span>'
        title_group = f'<div class="title-with-writer-note">{section[heading.start:heading.end]}{note}</div>'
        return section[:heading.start] + title_group + section[heading.end:]
    end = heading.inner - 1
    return section[:end] + f' data-handwritten-title="{escape(suffix)}"' + section[end:]


def render(brief_path, source_brief=None):
    """Return portable HTML and referenced asset paths for the shared output writer."""
    brief_path = brief_path.resolve()
    brief = json.loads(brief_path.read_text(encoding='utf-8')) if source_brief is None else deepcopy(source_brief)
    if not isinstance(brief, dict):
        raise ValueError('内容清单用一组字段填写')
    title = course_pages.words(brief.get('演示名称'), '演示名称')
    brief = outline.prepare(brief)
    requests = brief.get('页面')
    if not isinstance(requests, list) or not requests:
        raise ValueError('页面至少填写一项')
    background = brief.get('背景', 'white')
    if background not in ('white', 'paper'):
        raise ValueError('背景填写 white 或 paper')
    page_ids = []
    for n, row in enumerate(requests, 1):
        if not isinstance(row, dict):
            raise ValueError(f'第 {n} 页用一组字段填写')
        ident = row.setdefault('标识', f'page-{n:02d}')
        if not isinstance(ident, str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,63}', ident):
            raise ValueError(f'第 {n} 页标识使用小写英文字母、数字或连字符，以字母开头')
        if ident in page_ids:
            raise ValueError(f'第 {n} 页标识重复：{ident}')
        page_ids.append(ident)
    bundle = json.loads(CATALOG.read_text(encoding='utf-8'))
    source = TEMPLATE.read_text(encoding='utf-8')
    matches = list(SECTIONS.finditer(source))
    fragments = {re.search(r'data-layout="([^"]+)"', match[0])[1]: match[0] for match in matches}
    layouts = all_layouts()
    sections, pages, plans, meta, chapters, files = [], [], [], [], [], {}
    errors, notices = [], []
    rendered_layouts = set()
    handwritten_titles = False
    song_titles = False
    interactive_script = False
    media_display_titles = media_script_notes = media_wide_gaps = False
    for n, row in enumerate(requests, 1):
        try:
            with warnings.catch_warnings(record=True) as captured:
                warnings.simplefilter('always', LayoutWarning)
                style = get_layout(row['版式'], layouts)
                layout = style['id']
                variant = outline.legacy_variant(row)
                rendered_layout = variant or layout
                if rendered_layout == 'semantic-title-card' and row.get('说明'):
                    raise ValueError('封面题签请填英文副题，中文说明请放在导入页')
                if '英文副题' in row and rendered_layout not in ('semantic-title-card','chapter-break','quote-pair'):
                    raise ValueError('「英文副题」用于封面、章节过渡、重点文字海报或引语对读')
                if '英文短句' in row and (row['版式'] != '语义封面' or '文字' in row):
                    raise ValueError('「英文短句」是旧式语义封面字段，其他封面请填写「英文副题」')
                if '落款' in row and rendered_layout != 'english-signoff':
                    raise ValueError('手写「落款」请使用英文落款版式')
                if '图文题记' in row and rendered_layout != 'media-panel':
                    raise ValueError('「图文题记」用于单图配正文')
                page_style = get_layout(variant, layouts) if variant else style
                if layout=='project-milestones' and '里程碑' in row:
                    section,page,motion=editorial_pages.milestones(row,n,style['motion'])
                elif rendered_layout in interactive_pages.LAYOUTS:
                    section, page, motion = interactive_pages.render(rendered_layout, row, n, brief_path.parent, files)
                elif rendered_layout in adaptive_pages.LAYOUTS:
                    section, page, motion = adaptive_pages.render(rendered_layout, row, n, brief_path.parent, files, page_ids)
                elif rendered_layout in course_pages.LAYOUTS:
                    section, page, motion = course_pages.render(rendered_layout, row, n, brief_path.parent, files)
                else:
                    seed = page_style['seed']
                    section, page = new_page(fragments[seed['layout']], seed, row, n,
                                             brief_path.parent, files, layout)
                    motion = page_style['motion']
                    if rendered_layout == 'works-wall':
                        row.pop('入场', None)
                if page['layout'] != layout:
                    section = section.replace(f'data-layout="{rendered_layout}"', f'data-layout="{layout}"', 1)
                    page['layout'] = layout
                if variant == 'demo-explanation':
                    title_size = units(row['标题'])
                    size = 'short' if title_size <= 7 else 'medium' if title_size <= 10 else 'long'
                    section = section.replace('class="editorial-head"',
                                              f'class="editorial-head" data-composition="interface" data-size="{size}"', 1)
                suffix = course_pages.words(row.get('手写尾题'), '手写尾题', required=False)
                face = row.get('标题字形')
                if face not in (None,'随版式','寒蝉端黑宋','猴尊宋体'):
                    raise ValueError('标题字形填写「随版式」「寒蝉端黑宋」或「猴尊宋体」')
                if face == '猴尊宋体' and layout != 'chapter-break':
                    if layout != 'media-panel' or variant:
                        raise ValueError('猴尊宋体宽字距样式适用于编号章节或自由图文')
                    heading = Section(section).select('h1')
                    section = section[:heading.inner-1] + ' data-title-face="houzun"' + section[heading.inner-1:]
                    media_display_titles = True
                if layout == 'media-panel' and not variant:
                    media_script_notes |= bool(row.get('图文题记'))
                    media_wide_gaps |= row.get('图文间距') == '宽'
                if suffix and (layout == 'video-playlist' or page.get('chart', {}).get('kind') == '前后对照'):
                    section = with_handwritten_title(section, suffix, layout)
                    interactive_script = True
                elif suffix and rendered_layout in interactive_pages.LAYOUTS:
                    interactive_script = True
                elif suffix:
                    if layout == 'english-signoff':
                        raise ValueError('英文落款版式请用「落款」填写英文')
                    section = with_handwritten_title(section, suffix, rendered_layout)
                    handwritten_titles = True
                if face == '寒蝉端黑宋':
                    heading = Section(section).select('h1')
                    section = section[:heading.inner-1] + ' data-title-face="song"' + section[heading.inner-1:]
                    song_titles = True
                chapter = course_pages.words(row.get('章节', '本演示'), '章节')
                notices.extend(f'第 {n} 页：{item.message}' for item in captured)
            sections.append(section)
            pages.append(page)
            rendered_layouts.add(rendered_layout)
            plans.append(dict(motion, page=n, layout=layout, title=page['title']))
            rule = page_style.get('rules') or course_pages.LAYOUT_RULES.get(rendered_layout)
            if rendered_layout == 'data-table':
                rule = adaptive_pages.table_rule(row.get('表头配色') or '石墨')
            if row.get('重点样式') == '海报':
                rule = course_pages.FOCUS_POSTER_RULE if '主题图' in row else course_pages.FOCUS_TEXT_RULE
            if rendered_layout == 'scene-gallery' and '素材' in row:
                rule = FOUR_FRAME_RULE
            meta.append(dict(title=page['title'].replace('\n', ' '), layout=layout,
                             chapterName=chapter, note=rule or style['useWhen']))
            if not chapters or chapters[-1]['name'] != chapter:
                chapters.append(dict(name=chapter, first=n, last=n))
            else:
                chapters[-1]['last'] = n
        except (KeyError, ValueError, TypeError, AttributeError, OSError) as error:
            errors.extend(f'第 {n} 页（{row.get("标题", row["标识"])}）：{line}'
                          for line in str(error).splitlines())
    if errors:
        raise ValueError('\n'.join(errors))
    for chapter in chapters:
        first, last = chapter['first'], chapter['last']
        chapter['pageRange'] = f'{first:02d}' if first == last else f'{first:02d}～{last:02d}'

    html = source[:matches[0].start()] + '\n'.join(sections) + source[matches[-1].end():]
    content = dict(version=bundle['version'], typography=bundle['typography'], pages=pages)
    html = replace_once(html, r'<script type="application/json" id="deck-content">.*?</script>',
                        '<script type="application/json" id="deck-content">'+js(content)+'</script>', re.S)
    for key, value in [('META', meta), ('CHAPTERS', chapters), ('MOTION_PLAN', plans)]:
        html = replace_once(html, rf'^const {key}=.*;$', f'const {key}={js(value)};', re.M)
    html = replace_once(html, r'<title>.*?</title>', '<title>'+escape(title)+'</title>')
    html = replace_once(html, r'<span class="brand-full">.*?</span>',
                        '<span class="brand-full">'+escape(title)+'</span>')
    course_css = (TEMPLATE.parent / 'course.css').read_text(encoding='utf-8')
    course_css += '\n' + (TEMPLATE.parent / 'adaptive.css').read_text(encoding='utf-8')
    if any(row.get('重点样式') == '海报' and '主题图' in row for row in requests):
        course_css += '\n' + (TEMPLATE.parent / 'focus-poster.css').read_text(encoding='utf-8')
    focus_text_posters = any(row.get('重点样式') == '海报' and '主题图' not in row for row in requests)
    if focus_text_posters:
        course_css += '\n' + (TEMPLATE.parent / 'focus-text-poster.css').read_text(encoding='utf-8')
    if media_display_titles or media_script_notes or media_wide_gaps:
        course_css += '\n' + (TEMPLATE.parent / 'media-composition.css').read_text(encoding='utf-8')
    if any(row['版式'] == 'data-table' and row.get('表头配色') == '暖金' for row in requests):
        course_css += '\n' + (TEMPLATE.parent / 'editorial-media.css').read_text(encoding='utf-8')
    if 'video-playlist' in rendered_layouts:
        course_css += '\n' + (TEMPLATE.parent / 'video-playlist.css').read_text(encoding='utf-8')
    if any(len(page.get('playlist', ())) == 1 for page in pages):
        course_css += '\n' + (TEMPLATE.parent / 'single-video.css').read_text(encoding='utf-8')
    if any(row['版式'] == 'project-milestones' and row.get('里程碑样式') == '卡片' for row in requests):
        course_css += '\n' + (TEMPLATE.parent / 'milestone-cards.css').read_text(encoding='utf-8')
    used_layouts = {page['layout'] for page in pages} | rendered_layouts
    interactive = bool(used_layouts & interactive_pages.LAYOUTS.keys())
    if interactive:
        course_css += '\n' + (TEMPLATE.parent / 'interactive-pages.css').read_text(encoding='utf-8')
    has_flows = ' data-flow="' in html
    if has_flows:
        course_css += '\n' + (TEMPLATE.parent / 'flow-diagram.css').read_text(encoding='utf-8')
    has_chart_controls = any(page.get('chart') for page in pages)
    if has_chart_controls:
        course_css += '\n' + (TEMPLATE.parent / 'interactive-charts.css').read_text(encoding='utf-8')
    for layout in ('point-summary', 'relationship-diagram'):
        if layout in used_layouts:
            course_css += '\n' + (TEMPLATE.parent / f'{layout}.css').read_text(encoding='utf-8')
    font_loads = []
    if used_layouts & course_pages.TYPOGRAPHY_LAYOUTS:
        course_css += '\n' + (TEMPLATE.parent / 'typography-pages.css').read_text(encoding='utf-8')
    if used_layouts & structure_pages.LAYOUTS.keys():
        course_css += '\n' + (TEMPLATE.parent / 'structure-pages.css').read_text(encoding='utf-8')
    if ' data-composition="' in html:
        course_css += '\n' + (TEMPLATE.parent / 'composition.css').read_text(encoding='utf-8')
    if 'quote-pair' in used_layouts:
        course_css += '\n' + (TEMPLATE.parent / 'quote-pair.css').read_text(encoding='utf-8')
    if used_layouts & {'manuscript-quote', 'notes-to-book', 'quote-pair', 'close-read'}:
        course_css += ('\n@font-face{font-family:White Quote;src:url("assets/fonts/ZhuqueFangsong-Regular.ttf") '
                       'format("truetype");font-weight:400;font-display:swap}')
        font_loads.append('  document.fonts.load(\'400 66px "White Quote"\'),')
        for font_file in ('ZhuqueFangsong-Regular.ttf', 'OFL-ZhuqueFangsong.txt'):
            asset = f'assets/fonts/{font_file}'
            files[asset] = SKILL_ROOT / asset
    if handwritten_titles or song_titles:
        title_css = (TEMPLATE.parent / 'handwritten-title.css').read_text(encoding='utf-8')
        if not song_titles:
            title_css = re.sub(r'@font-face\s*\{[^{}]*ChillDuanHeiSong-Bold\.otf[^{}]*\}', '', title_css)
        course_css += '\n' + title_css
    if song_titles:
        font_loads.append('  document.fonts.load(\'700 88px "White Song"\'),')
        for font_file in ('ChillDuanHeiSong-Bold.otf', 'OFL-ChillDuanHeiSong.txt'):
            asset = f'assets/fonts/{font_file}'
            files[asset] = SKILL_ROOT / asset
    if font_loads:
        html = replace_once(
            html, r'^const typefacesReady=Promise\.allSettled\(\[$',
            'const typefacesReady=Promise.allSettled([\n' + '\n'.join(font_loads), re.M,
        )
    if background == 'paper' or any(page.get('topicCards') == 'paper' for page in pages):
        files['assets/paper-v2.png'] = SKILL_ROOT / 'assets/paper-v2.png'
    if background == 'paper':
        course_css += ('\n.slide.white{background:linear-gradient(155deg,#ffffff80,#ffffff5c),'
                       '#fafafa url("assets/paper-v2.png") center/cover no-repeat}')
        html = replace_once(html, r'<body class="presentation">', '<body class="presentation" data-background="paper">')
    if any(page.get('sceneVideos') for page in pages):
        course_css += '\n.scene-image .scene-video{display:block;position:absolute;inset:0;width:100%;height:100%;background:#f1efeb}'
        html = html.replace('.phone-screen video', '.phone-screen video,.scene-image video')
    balance = ' data-balance="' in html
    if balance:
        course_css += '\n[data-balance]{text-wrap:balance}\n[data-balance] .word{white-space:nowrap}'
    html = html.replace('</style>', '\n' + course_css + '\n</style>', 1)
    course_js = (TEMPLATE.parent / 'course.js').read_text(encoding='utf-8')
    if 'video-playlist' in used_layouts:
        course_js += '\n' + (TEMPLATE.parent / 'video-playlist.js').read_text(encoding='utf-8')
    else:
        html = html.replace('attachCoursePlaylists(contentSlots.data,slides)', 'new Map()')
    if balance:
        course_js += '\n' + (TEMPLATE.parent / 'wrap-text.js').read_text(encoding='utf-8')
    wide = "ratios[0] >= 2.6 && page.classList.contains('media-short-copy') ? 1060 : "
    course_js = course_js.replace('/* Extra width for panoramic images. */', wide if ' media-short-copy"' in html else '')
    title_note_js = (TEMPLATE.parent / 'media-title-note.js').read_text(encoding='utf-8') if media_script_notes else ''
    course_js = course_js.replace('    /* Arrange the optional media title note here. */\n', title_note_js)
    focus_hook = '  arrangeFocusPoster(slide);\n' if focus_text_posters else ''
    course_js = course_js.replace('  /* Arrange the optional focus poster here. */\n', focus_hook)
    if focus_text_posters:
        course_js = (TEMPLATE.parent / 'focus-text-poster.js').read_text(encoding='utf-8') + '\n' + course_js
    if interactive:
        course_js += '\n' + (TEMPLATE.parent / 'interactive-pages.js').read_text(encoding='utf-8')
    if has_flows:
        course_js += '\n' + (TEMPLATE.parent / 'flow-diagram.js').read_text(encoding='utf-8')
    if has_chart_controls:
        course_js += '\n' + (TEMPLATE.parent / 'interactive-charts.js').read_text(encoding='utf-8')
        html = replace_once(html, r'^const courseMedia=', 'attachDataCharts(contentSlots.data,slides);\nconst courseMedia=', re.M)
    html = replace_once(html, r'^const META=', course_js + '\nconst META=', re.M)
    html = replace_once(html, r'<span class="draft-label">.*?</span>', '')
    html = replace_once(html, r'id="page-title">[^<]*', 'id="page-title">'+escape(meta[0]['title']))
    html = replace_once(html, r'aria-live="polite">\d+ / \d+', f'aria-live="polite">01 / {len(pages):02d}')

    roles = {slot['fontRole'] for page in pages for slot in page['textSlots']}
    has_script_subtitle = any(page.get('chapterSubtitle') or page.get('quoteSubtitle') for page in pages)
    has_loop_goal = any(row.get('关系') == '闭环' and row.get('目标') for row in requests)
    has_point_footer = any(row['版式'] == 'point-summary' and row.get('页尾') for row in requests)
    fonts = [('NotoSansSC-VariableFont_wght.ttf', True),
             ('WindSong-Regular.ttf', 'art' in roles or handwritten_titles or interactive_script or has_script_subtitle or media_script_notes or 'english-signoff' in used_layouts),
             ('HouZunSongTi.ttf', 'display' in roles or media_display_titles or has_point_footer or has_loop_goal or 'chapter-break' in used_layouts)]
    for font, needed in fonts:
        asset = f'assets/fonts/{font}'
        if needed:
            files[asset] = SKILL_ROOT / asset
        else:
            html = re.sub(r'@font-face\{[^{}]*' + re.escape(asset) + r'[^{}]*\}', '', html)
    if 'assets/fonts/WindSong-Regular.ttf' in files:
        files['assets/fonts/OFL-WindSong.txt'] = SKILL_ROOT / 'assets/fonts/OFL-WindSong.txt'
    license_file = 'assets/fonts/OFL-NotoSansSC.txt'
    files[license_file] = SKILL_ROOT / license_file
    if 'assets/fonts/HouZunSongTi.ttf' in files:
        license_file = 'assets/fonts/OFL-HouZunSongTi.txt'
        files[license_file] = SKILL_ROOT / license_file
    notice = (SKILL_ROOT / 'LICENSE').read_text(encoding='utf-8').strip()
    html = html.replace('<!doctype html>', '<!doctype html>\n<!-- SlideCraft playback code\n' + notice + '\n-->', 1)
    for asset, path in files.items():
        if not path.is_file():
            raise ValueError('缺少素材：'+asset)
    return html, {Path(asset): path for asset, path in files.items()}, brief, notices


def inspect_variant(brief):
    """Explain the public variants' named slots without changing a rendered deck."""
    layout, fields = brief['版式'], brief['文字']
    if layout in ('skills-overview', 'skills-breakdown'):
        if layout == 'skills-overview':
            brief['标题'] = '角色的三项能力'
            fields.update({f'skill-{i}': '能力' + n for i, n in enumerate('一二三', 1)})
        else:
            brief['标题'] = '能力一'
            for i, n in enumerate('一二三四', 1):
                fields[f'col-{i}'] = '维度' + n
                fields[f'col-{i}-item-1'] = '关键做法'
            fields['col-2-item-2'] = fields['col-3-item-2'] = '补充细节'
    elif layout in ('scene-gallery', 'demo-explanation'):
        actions = layout == 'demo-explanation'
        brief['标题'] = '界面功能名称' if actions else '组图主题'
        for i, (n, word) in enumerate(zip('一二三四', ('One','Two','Three','Four'))):
            if actions:
                fields[f'text-{3*i+2:02}'] = 'Action ' + word
                fields[f'text-{3*i+3:02}'] = f'写明第{n}项功能怎么用。'
                fields[f'text-{3*i+4:02}'] = '补充' + ('使用场景','入口位置','使用条件','操作结果')[i]
            else:
                fields[f'text-{3*i+1:02}'] = '素材' + n
                fields[f'text-{3*i+2:02}'] = 'Item ' + word
    elif layout == 'manuscript-gallery':
        brief.update(标题='手稿主题', 手写尾题='Source Notes')
        fields['text-02'] = '说明材料的范围或共同主题。'
        for i, n in enumerate('一二三', 1):
            fields[f'text-{3*i:02}'] = '材料标题' + n
            fields[f'text-{3*i+1:02}'] = f'摘录第{n}份材料的原文。'
            fields[f'text-{3*i+2:02}'] = '材料出处' + n
    elif layout == 'reference-result':
        brief['标题'] = '对照主题'
        fields.update({'text-02':'Result','text-04':'改动说明','text-05':'写明保留了什么、调整了哪里以及调整的原因。'})
    elif layout == 'featured-project':
        brief['标题'] = '项目名称'
        fields.update({'lead':'用一句话说明项目目标、范围或服务对象。','followers-label':'指标变化',
                       'peak-label':'关键指标','independent-label':'成果总量','independent':'24 项'})
        fields.update({f'flow-{i}':'阶段'+n for i,n in enumerate('一二三四', 1)})
        fields.update({f'phone-{i}-caption':'成果'+n for i,n in enumerate('一二三', 1)})
    elif layout == 'works-wall':
        brief.update(标题='作品展示主题', 手写尾题='Selected Works')
        fields.update({'series':'作品系列名称','series-label':'累计指标','series-note':'说明作品的选取标准或统计范围。'})
        fields.update({f'work-{i}-caption':'作品'+n for i,n in enumerate('一二三四五六七八', 1)})


def inspect(style):
    if style['id'] in interactive_pages.LAYOUTS:
        return interactive_pages.inspect(style['id'])
    if style['id'] in adaptive_pages.LAYOUTS:
        result = adaptive_pages.inspect(style['id'])
        if style['id'] in outline.LEGACY_VARIANTS:
            field, variants = outline.LEGACY_VARIANTS[style['id']]
            layouts = all_layouts()
            for name, layout in variants.items():
                example = inspect(get_layout(layout, layouts))['清单示例']
                result[name] = dict(example, 版式=style['id'], **{field:name})
                if layout == 'scene-gallery':
                    mixed = dict(result[name], 图文样式='四格相纸', 场景='视频展示')
                    mixed['素材'] = dict(mixed.pop('图片'))
                    mixed['素材']['media-01'] = {'文件': '素材/竖屏片段.mp4', '封面': '素材/竖屏封面.jpg',
                                              '说明': '第一格的视频内容', '适配': 'contain'}
                    result['四格相纸混排'] = mixed
        return result
    if style['id'] in course_pages.LAYOUTS:
        return course_pages.inspect(style['id'])
    seed = style['seed']
    primary = primary_slot(seed)
    brief = {'版式':style['id'],'标题':primary['value'] if primary else seed['title']}
    if style['id'] == 'demo-explanation':
        brief['短词用途'] = '题记'
    brief['文字'] = {field_key(s):s['value'] for s in seed['textSlots'] if s!=primary and not fixed_text(seed['layout'],s)}
    roles = {field_key(s):s['role'] for s in seed['assetSlots']}
    if style['id'] in ('skills-overview', 'skills-breakdown'):
        roles['chef'] = '同一角色的插画'
    if seed['assetSlots'] and seed['layout'] not in MATERIAL_LAYOUTS:
        brief['图片'] = {key:{'文件':f'素材/{key}.png','说明':role} for key, role in roles.items()}
    if seed.get('pinboard'):
        brief['便签'] = [{'标题':n['title'],'说明':n['body'],**({'强调':True} if n.get('emphasis') else {})}
                         for n in seed['pinboard']['notes']]
    if seed.get('knowledge'):
        brief['要点'] = [{'标题':n['title'],'说明':n['body'],**({'补充':n['meta']} if n.get('meta') else {})}
                         for n in seed['knowledge']['items']]
    if seed.get('reportData'):
        d=seed['reportData']
        brief['数据'] = {'目标':d['target'],'实际':d['actual'],'新增客户':d['newCustomers'],'时段':d['period'],
                         '品类':[{'名称':x['label'],'件数':x['count']} for x in d['categories']]}
    inspect_variant(brief)
    if style['id'] == 'semantic-title-card':
        brief = {'版式': style['id'], '场景': '封面标题', '标题': '演示主标题',
                 '主题图': brief['图片']['media-01'], '英文副题': 'English Subtitle'}
    if style['id'] == 'project-milestones':
        brief={'版式':style['id'],'标题':'阶段成果主题','里程碑样式':'卡片','手写尾题':'Milestones',
            '标题字形':'寒蝉端黑宋','重点节点':3,'里程碑':[
            {'时间':'第 1 周','事件':'阶段任务一','成果':'6 项成果'},
            {'时间':'第 3 周','事件':'阶段任务二','成果':'12 项成果'},
            {'时间':'第 6 周','事件':'阶段任务三','成果':'18 项成果'}]}
    brief['标识'] = style['id']
    return {'名称':style['name'],'适用':style['useWhen'],'布局':style['rules'],
            '入场':style['motion']['entrance'],'离场':style['motion']['exit'],
            **({'编号步骤':{'标题':'流程主题','步骤':['动作标题一','动作标题二','动作标题三','动作标题四'],
                         '重点步骤':2}} if style['id']=='project-milestones' else {}),
            '清单示例':brief,'文字行数':{field_key(s):s['limits']['maxLines'] for s in seed['textSlots']},
            '短标签字数':{},
            '图片位置':{field_key(s):{'用途':roles[field_key(s)],'比例':s['frameRatio'],'适配':s['fit'],
                                    '可沿用底图':seed['layout'] in MATERIAL_LAYOUTS} for s in seed['assetSlots']}}
