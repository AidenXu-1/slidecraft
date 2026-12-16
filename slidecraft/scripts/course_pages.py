from hashlib import sha256
from html import escape
from pathlib import Path
import math
import re
import unicodedata
from urllib.parse import urlsplit

import structure_pages


LAYOUTS = {
    'chapter-break': ('章节过渡', '切到新主题时留一拍，用标题预告接下来讲什么'),
    'video-playlist': ('分组视频案例', '单片聚焦一个画面，多片按剧照挑选，点开按原比例放映'),
    'manuscript-quote': ('手稿与引文', '把手迹和一段需要读清的中文引文放在一页'),
    'english-signoff': ('英文落款', '用短英文为一个主题收尾'),
    **structure_pages.LAYOUTS,
}
TYPOGRAPHY_LAYOUTS = {'manuscript-quote', 'english-signoff'}
LAYOUT_RULES = {
    'chapter-break': '大章号从上半段开始渐隐，章名盖在章号下部。编号章节可选宽字距猴尊宋体，章号的数字也稍微拉开。可用金黄强调一词，英文副题用手写体居中。',
    'video-playlist': '横屏 16:9 单片放大、双片对照或三片并排。竖屏 9:16 默认加细边手机框。封面和放映保留原片比例，返回时保留所选片段。',
    'manuscript-quote': '标题居中在左侧手稿正上方。右侧仿宋引文与手稿纸卡对中，出处紧贴手稿。',
    'english-signoff': '沿用原稿的双行落款。上行是 156 px 暗红 Cherolina，下行是 44 px 黑体，中文行高 1.2 倍，两行间距 38 px，整体居中。',
    **structure_pages.LAYOUT_RULES,
}
MOTION_LABELS = {
    'chapter-break': ('标题组居中轻微放大淡入', '标题组原地淡出'),
    'video-playlist': ('标题先出现，剧照与观察点随后淡入', '标题和剧照原地淡出'),
    'manuscript-quote': ('标题从上向下淡入，手稿轻抬，仿宋引文随后从右向左淡入', '标题轻抬淡出，手稿与引文各自小幅退回淡出'),
    'english-signoff': ('中英文字作为一个整体居中轻微放大淡入', '整组原地淡出'),
    **structure_pages.MOTION_LABELS,
}
FOCUS_POSTER_RULE = '重点短句分两行错落排列，第二行用暗红，配一幅贴题的插画和一句简短提示。'
FOCUS_POSTER_MOTION = ('标题与插画整组轻微放大淡入', '整组原地淡出')
FOCUS_TEXT_RULE = '用大号宋体突出重点。两行标题的第二行从第一行末字下方起排，空间不足时从倒数第二字下方起排。下方可放英文手写副题。'
IMAGES = {'.png', '.jpg', '.jpeg', '.webp', '.svg', '.avif', '.gif'}
VIDEOS = {'.mp4', '.webm'}
SEMANTIC_COVER_TITLE_WIDTH = 10


def file_digest(path):
    digest = sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def local_asset(value, base, files, extensions, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'填写{label}的文件路径')
    path = (base / value).resolve()
    suffix = path.suffix.lower()
    if suffix not in extensions or not path.is_file() or not path.stat().st_size:
        raise ValueError(f'{label}文件缺失、为空或格式不符：{value}')
    # Content-addressed paths remain stable after a deck is moved.
    target = f'assets/user/{file_digest(path)[:24]}{suffix}'
    files[target] = path
    return target


def words(value, label, required=True):
    if value is None and not required:
        return ''
    if not isinstance(value, str) or (required and not value.strip()):
        raise ValueError(f'填写{label}')
    return value.strip()


def text_units(value):
    return sum(1 if unicodedata.east_asian_width(c) in 'WFA' else .55 for c in value)


def line_count(value, width):
    if not value:
        return 0
    return sum(max(1,math.ceil(text_units(line)/max(1,width))) for line in value.split('\n'))


def phrase_lines(text, width):
    """Split two-line prose at the most even punctuation break. Keep the source intact."""
    size = text_units(text)
    if '\n' not in text and width < size <= width * 2:
        cuts = [m.end() for m in re.finditer(r'[。，！？；]', text) if m.end() < len(text)]
        if cuts:
            cut = min(cuts, key=lambda i: abs(2 * text_units(text[:i]) - size))
            left, right = text[:cut], text[cut:]
            if max(text_units(left), text_units(right)) <= width:
                return escape(left) + '<br>' + escape(right)
    return escape(text)


def balance_attr(value, width):
    """Leave comfortable line endings alone. The browser chooses the final breaks."""
    capacity = max(1, int(width))  # A partial column cannot hold another Chinese character.
    for line in value.splitlines():
        size = text_units(line)
        if size > width and size % capacity <= max(4, capacity * .28):
            return f' data-balance="{capacity}"'
    return ''


def short_script(value, label, *, dotted=False):
    value = words(value, label)
    check = value.replace(' · ', ' ') if dotted else value
    if len(value) > 36 or len(check.split()) > 4 or not re.fullmatch(r"[A-Za-z]+(?:[ '’-][A-Za-z]+)*", check):
        raise ValueError(f'{label}填写一行短英文，最多 4 个词、36 个字符')
    return value


def step(selector, role, kind='up', delay=0, duration=450, distance=24, exit_kind=None, stagger=0):
    result = dict(selector=selector, role=role, kind=kind, delay=delay,
                  duration=duration, distance=distance, stagger=stagger)
    if exit_kind:
        result['exitKind'] = exit_kind
    return result


def highlighted_heading(title, highlight):
    before, _, after = title.rpartition(highlight)
    return f'{escape(before)}<span class="chapter-highlight">{escape(highlight)}</span>{escape(after)}'


def chapter(row, title):
    if '主题图' in row:
        raise ValueError('章节过渡可用海报样式放主题图，或将图放到封面和图文页')
    number = escape(words(row.get('章号'), '章号', required=False))
    if words(row.get('说明'), '说明', required=False):
        raise ValueError('章节标题下方使用「英文副题」排手写题签，中文说明请放在内容页')
    script = words(row.get('英文副题'), '英文副题', required=False)
    numbered = bool(re.fullmatch(r'[0-9０-９]{1,3}',number))
    houzun = row.get('标题字形') == '猴尊宋体'
    if houzun and not numbered:
        raise ValueError('猴尊宋体宽字距样式需要填写数字章号')
    title_face = ' data-title-face="houzun"' if houzun else ''
    numeric = ' numeric-ordinal' if numbered else ''
    lockup = ' is-numbered' if numbered else ''
    highlight = words(row.get('强调词'), '强调词', required=False)
    heading = escape(title)
    if highlight:
        if not numbered or '\n' in highlight or highlight not in title:
            raise ValueError('编号章节的强调词须选自主标题，且在同一行')
        heading = highlighted_heading(title, highlight)
    numeral = f'<p class="chapter-ordinal{numeric}">{number}</p>' if number else ''
    preview = f'<p class="chapter-teaser is-script" lang="en">{escape(script)}</p>' if script else ''
    content = (
        f'<div class="chapter-lockup{lockup}" data-measure>'
        f'{numeral}<h1{title_face}>{heading}</h1>{preview}</div>'
    )
    return content, ({'chapterSubtitle':script} if script else {}), [step('.chapter-lockup', '章节标题组', 'zoom', exit_kind='fade')]


def focus_poster(row, title, base, files):
    lines = title.split('\n')
    if len(lines) != 2 or any(not line.strip() for line in lines):
        raise ValueError('海报式重点页的标题需要按语意分成两行')
    size = min(192, math.floor(650 / (max(text_units(line) for line in lines) * 1.05)))
    if size < 81:
        raise ValueError('海报式重点页适合短句，请缩短两行标题或选择常规章节样式')
    lead = words(row.get('说明'), '说明', required=False)
    if line_count(lead, 22) > 3:
        raise ValueError('海报式重点页适合一句简短提示，较长的说明请另排')
    if any(row.get(key) for key in ('章号', '强调词', '英文副题', '手写尾题')):
        raise ValueError('海报式重点页使用两行标题和主题图')
    art = row.get('主题图')
    if isinstance(art, str):
        art = {'文件': art}
    if not isinstance(art, dict) or set(art) - {'文件', '说明'}:
        raise ValueError('主题图填写文件和图片说明')
    src = local_asset(art.get('文件'), base, files, IMAGES, '主题图')
    alt = words(art.get('说明', ''), '主题图说明', required=False)
    row['主题图'] = dict(art, 文件=src)
    heading = '\n'.join(f'<span>{escape(line)}</span>' for line in lines)
    teaser = f'<p class="chapter-teaser">{escape(lead)}</p>' if lead else ''
    body = (
        f'<div class="chapter-lockup focus-poster" style="--focus-size:{size}px">'
        f'<div class="focus-poster-copy"><h1 data-measure>{heading}</h1>{teaser}</div>'
        f'<figure class="focus-poster-art"><img src="{escape(src)}" alt="{escape(alt)}"></figure></div>'
    )
    return body, {}, [step('.chapter-lockup', '标题与插画', 'zoom', exit_kind='fade')]


def focus_title_fits(title):
    lines = title.split('\n')
    capacity = 12 if len(lines) == 2 else 14
    return len(lines) <= 2 and all(line.strip() and text_units(line) <= capacity for line in lines)


def focus_text(row, title):
    lines = title.split('\n')
    if len(lines) > 2 or any(not line.strip() for line in lines):
        raise ValueError('重点文字海报的标题请按语意排成一行或两行')
    if any(row.get(key) for key in ('章号', '手写尾题')):
        raise ValueError('重点文字海报使用主标题、可选强调词和简短副题')
    if words(row.get('说明'), '说明', required=False):
        raise ValueError('重点文字海报下方使用「英文副题」排手写题签，中文说明请另排')
    if not focus_title_fits(title):
        raise ValueError('重点文字海报适合短标题，较长的内容可沿用常规章节样式')
    highlight = words(row.get('强调词'), '强调词', required=False)
    if highlight and not any(highlight in line for line in lines):
        raise ValueError('强调词须选自主标题的同一行')
    heading = highlighted_heading(title, highlight) if highlight else escape(title)
    heading = '\n'.join(f'<span class="focus-title-line">{line}</span>' for line in heading.split('\n'))
    script = words(row.get('英文副题'), '英文副题', required=False)
    teaser = f'<p class="chapter-teaser is-script" lang="en">{escape(script)}</p>' if script else ''
    body = (
        '<div class="chapter-lockup focus-text-poster">'
        f'<div class="focus-text-copy"><h1 data-measure>{heading}</h1>{teaser}</div></div>'
    )
    data = {'chapterSubtitle': script} if script else {}
    return body, data, [step('.chapter-lockup', '重点标题与说明', 'zoom', exit_kind='fade')]


def seconds_label(value):
    if value is None:
        return ''
    value = int(value)
    return f'{value // 60}:{value % 60:02d}'


def read_clip(clip, base, files, position):
    if not isinstance(clip, dict):
        raise ValueError('每条样片用一组字段填写')
    label = f'第 {position} 条样片'
    title = words(clip.get('标题'), label + '标题')
    focus = words(clip.get('观察点'), label + '观察点')
    errors, paths = [], {}
    for key, allowed in (('视频', VIDEOS), ('封面', IMAGES)):
        try:
            paths[key] = local_asset(clip.get(key), base, files, allowed, label + key)
        except ValueError as error:
            errors.append(str(error))
    size = clip.get('尺寸')
    if (not isinstance(size, list) or len(size) != 2
            or any(type(part) is not int or part <= 0 for part in size)):
        errors.append(label + '尺寸填写实际宽、高，例如 [1920, 1080] 或 [1080, 1920]')
    duration = clip.get('秒数')
    if duration is not None and (type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0):
        errors.append(label + '秒数应为正数')
    source = words(clip.get('来源'), label + '来源', required=False)
    if source:
        parsed = urlsplit(source)
        if parsed.scheme not in {'http', 'https'} or not parsed.netloc:
            errors.append(label + '来源填写网页链接')
    excerpt = clip.get('节选', False)
    if not isinstance(excerpt, bool):
        errors.append(label + '节选填写 true 或 false')
    if errors:
        raise ValueError('\n'.join(errors))
    clip.update(paths)
    return dict(title=title, focus=focus, src=paths['视频'], poster=paths['封面'], size=size,
                duration=duration, source=source, excerpt=excerpt)


def film_choice(clip, index, single):
    name = escape(clip['title'])
    title = '' if single else f'<strong>{name}</strong>'
    timing = seconds_label(clip['duration'])
    w, h = clip['size']
    portrait = ' data-portrait' if w < h else ''
    note = '' if single and portrait else f'<span class="film-note">{escape(clip["focus"])}</span>'
    still = (f'<span class="film-still"><img src="{escape(clip["poster"])}" alt="">'
             '<span class="film-play" aria-hidden="true"></span></span>')
    if portrait:
        still = f'<span class="film-device">{still}</span>'
    return (
        f'<button type="button" class="film-choice" data-clip="{index}" aria-haspopup="dialog"'
        f' style="--ratio:{w/h:.8f}"{portrait}>{still}'
        f'<span class="film-caption">{title}{note}'
        f'<time>{timing}</time></span></button>'
    )


def film_program(clips):
    # Spread clips evenly, so a longer programme never ends on a lone thumbnail.
    groups = math.ceil(len(clips) / 3)
    count, extra = divmod(len(clips), groups)
    start = 0
    rows = []
    for group in range(groups):
        stop = start + count + (group < extra)
        choices = ''.join(film_choice(clips[i], i, len(clips) == 1) for i in range(start, stop))
        hidden = ' hidden' if group else ''
        ratios = [clip['size'][0]/clip['size'][1] for clip in clips[start:stop]]
        n = len(ratios)
        # Keep a common height and reserve enough caption width beneath narrow frames.
        if n == 1:
            height = min(880 if ratios[0] < 1 else 732, 1520 / ratios[0])
        else:
            available = 1664 - (n-1) * (68 if n == 2 else 42)
            height = min(612 if groups == 1 else 492, available / sum(ratios))
            narrow = [r for r in ratios if r * height < 320]
            if narrow and len(narrow) < n:
                height = min(height, (available - 320 * len(narrow)) / (sum(ratios) - sum(narrow)))
        rows.append(f'<div class="film-row" data-count="{n}" style="--height:{height:.3f}px"{hidden}>{choices}</div>')
        start = stop
    pager = ''
    if groups > 1:
        pager = (
            '<nav class="film-pager" aria-label="浏览片单">'
            '<button type="button" aria-label="上一组" disabled>‹</button>'
            f'<span aria-live="polite">1 / {groups}</span>'
            '<button type="button" aria-label="下一组">›</button></nav>'
        )
    return f'<div class="film-program">{"".join(rows)}{pager}</div>'


def film_screen(ident, multiple):
    navigation = ''
    if multiple:
        navigation = (
            '<button type="button" class="film-back" aria-label="上一段">‹</button>'
            '<button type="button" class="film-next" aria-label="下一段">›</button>'
        )
    return (
        f'<div class="film-screen" role="dialog" aria-modal="true" aria-labelledby="playing-{ident}" hidden>'
        '<button type="button" class="film-close" aria-label="返回演示">×</button>'
        f'{navigation}<figure class="course-media">'
        '<div class="course-player">'
        f'<video controls playsinline preload="none" aria-describedby="focus-{ident}"></video>'
        '<div class="course-video-fallback" hidden><img alt=""><span role="status">视频暂不可用</span></div>'
        '</div><figcaption class="course-media-meta">'
        f'<strong id="playing-{ident}"></strong>'
        f'<span id="focus-{ident}" class="course-focus"></span>'
        '<span data-excerpt hidden>节选</span>'
        '<a data-source-link target="_blank" rel="noopener noreferrer" hidden>原片 ↗</a>'
        '</figcaption></figure></div>'
    )


def playlist(row, title, base, files, ident):
    if words(row.get('说明'), '说明', required=False):
        raise ValueError('请把选片的讲解填到对应片段的「观察点」，或另排导入页')
    row.pop('播放器位置', None)
    design = row.get('片单排版')
    if design not in (None, '均衡'):
        raise ValueError('片单排版可填写「均衡」')
    clips = row.get('片单')
    if not isinstance(clips, list) or not clips:
        raise ValueError('片单至少填写一条视频')
    parsed, errors = [], []
    for i, clip in enumerate(clips, 1):
        try:
            parsed.append(read_clip(clip, base, files, i))
        except ValueError as error:
            errors.extend(str(error).splitlines())
    if errors:
        raise ValueError('\n'.join(errors))
    design = 'single' if len(parsed) == 1 else 'collection'
    portrait = len(parsed) == 1 and parsed[0]['size'][0] < parsed[0]['size'][1]
    orientation = ' data-portrait' if portrait else ''
    note = f'<p class="film-note">{escape(parsed[0]["focus"])}</p>' if portrait else ''
    compact = ' data-compact-title' if text_units(title) > 14 else ''
    content = (
        f'<div class="film-layout" data-playlist-design="{design}"{orientation}>'
        f'<header class="film-heading"><h1 data-measure{compact}>{escape(title)}</h1>{note}</header>'
        f'{film_program(parsed)}</div>{film_screen(ident, len(parsed) > 1)}'
    )
    steps = [step('.film-heading', '视频标题', distance=12, exit_kind='fade'),
             step('.film-program', '剧照与观察点', 'fade', delay=85, duration=400)]
    return content, dict(playlist=parsed), steps


def type_head(title, lead=''):
    description = f'<p data-measure>{escape(lead)}</p>' if lead else ''
    return f'<header class="type-head"><h1 data-measure>{escape(title)}</h1>{description}</header>'


def manuscript_quote(row, title, base, files):
    image = row.get('手稿')
    if not isinstance(image, dict):
        raise ValueError('手稿填写文件和图片说明')
    src = local_asset(image.get('文件'), base, files, IMAGES, '手稿')
    alt = words(image.get('说明', '手稿局部'), '手稿图片说明')
    image['文件'] = src
    source = words(row.get('出处'), '出处', required=False)
    caption = f'<figcaption data-measure>{escape(source)}</figcaption>' if source else ''
    quote = escape(words(row.get('引文'), '引文'))
    body = (
        f'<div class="quote-composition">{type_head(title)}'
        f'<figure class="quote-manuscript"><img src="{escape(src)}" alt="{escape(alt)}">{caption}</figure>'
        f'<blockquote class="type-quote" data-measure>{quote}</blockquote></div>'
    )
    return body, {}, [
        step('.type-head', '标题', 'down'),
        step('.quote-manuscript', '手稿与出处', 'paper', delay=90, duration=480),
        step('.type-quote', '仿宋引文', 'right', delay=150, duration=420),
    ]


def signoff(row, title):
    if words(row.get('说明'), '说明', required=False):
        raise ValueError('英文落款页保留主标题与落款，补充说明请放到内容页')
    signature = escape(short_script(row.get('落款'), '落款'))
    body = (
        '<div class="signoff-lockup" data-measure>'
        f'<p class="signoff-script" lang="en">{signature}</p>'
        f'<h1>{escape(title)}</h1></div>'
    )
    return body, {}, [step('.signoff-lockup', '中英落款组', 'zoom', duration=500, exit_kind='fade')]


def render(layout, row, number, base, files):
    title = words(row.get('标题'), '标题', required=layout != 'deliverable-list')
    ident = row['标识']
    motion_labels = MOTION_LABELS[layout]
    if layout == 'chapter-break':
        if row.get('重点样式') == '海报':
            if '主题图' in row:
                body, data, steps = focus_poster(row, title, base, files)
                motion_labels = FOCUS_POSTER_MOTION
            else:
                body, data, steps = focus_text(row, title)
        else:
            body, data, steps = chapter(row, title)
    elif layout == 'video-playlist':
        body, data, steps = playlist(row, title, base, files, ident)
    elif layout == 'manuscript-quote':
        body, data, steps = manuscript_quote(row, title, base, files)
    elif layout == 'deliverable-list':
        body = structure_pages.deliverables(row, title, words)
        data = {}
        steps = [step(**settings) for settings in structure_pages.MOTIONS[layout]]
    elif layout == 'english-signoff':
        body, data, steps = signoff(row, title)
    return wrap_page(layout, title, ident, number, body, data, steps, motion_labels)


def wrap_page(layout, title, ident, number, body, data, steps, motion_labels):
    active = ' active' if number == 1 else ''
    hidden = 'false' if number == 1 else 'true'
    label = escape(title.replace('\n', ' '))
    markup = (
        f'<section class="slide white {layout}{active}" id="slide-{ident}" data-slide="{number}" '
        f'data-layout="{layout}" aria-hidden="{hidden}" aria-label="第 {number} 页 {label}">'
        f'{body}</section>'
    )
    entrance, exit_description = motion_labels
    motion = dict(steps=steps, entrance=entrance, exit=exit_description)
    page = dict(number=number, title=title, layout=layout, textSlots=[], assetSlots=[], **data)
    return markup, page, motion


def inspect(layout):
    examples = {
        'chapter-break': {'标题': '本章核心主题', '章号': '01', '标题字形': '猴尊宋体',
                          '强调词': '核心主题', '英文副题': 'Chapter Subtitle'},
        'video-playlist': {'标题': '双片对照主题', '手写尾题': 'Side by Side', '片单': [
            {'标题': '第一段片名', '观察点': '指出第一段要看的细节', '视频': '素材/横屏片段一.mp4',
             '封面': '素材/横屏封面一.jpg', '尺寸': [1920, 1080], '秒数': 26, '节选': False},
            {'标题': '第二段片名', '观察点': '说明同一细节有何变化', '视频': '素材/横屏片段二.mp4',
             '封面': '素材/横屏封面二.jpg', '尺寸': [1920, 1080], '秒数': 12},
        ]},
        'manuscript-quote': {'标题': '手稿主题', '引文': '摘录手稿原文，\n保留原句和断行。',
                             '出处': '手稿出处', '手稿': {'文件': '素材/手稿.jpg', '说明': '与引文对应的手稿局部'}},
        'english-signoff': {'标题': '收尾主题', '落款': 'Closing Signature'},
        **structure_pages.EXAMPLES,
    }
    name, use = LAYOUTS[layout]
    entrance, exit_description = MOTION_LABELS[layout]
    result = {'名称': name, '适用': use, '布局': LAYOUT_RULES[layout], '入场': entrance, '离场': exit_description,
              '清单示例': {'标识': layout, '版式': layout, **examples[layout]}}
    if layout == 'chapter-break':
        result['重点文字海报'] = {'场景': '关键词与重点', '版式': layout, '重点样式': '海报',
                           '标题': '一句话\n点明重点', '强调词': '重点', '英文副题': 'Key Takeaway'}
    elif layout == 'video-playlist':
        for orientation, size, order in [('横屏', [1920, 1080], '一二三'), ('竖屏', [1080, 1920], '一二')]:
            clip = dict(标题='影片名称', 视频=f'素材/{orientation}片段.mp4', 封面=f'素材/{orientation}封面.jpg',
                        尺寸=size, 秒数=26)
            result[orientation + '单片'] = {'版式': layout, '标题': orientation + '视频标题', '手写尾题': 'Film Title',
                                         '片单': [dict(clip, 观察点='用一句话提示观众看哪里')]}
            result[orientation + '多片'] = dict(版式=layout, 标题=orientation + '片单标题', 手写尾题='Selected Scenes',
                片单=[dict(clip, 标题=f'第{n}段片名', 视频=f'素材/{orientation}片段{n}.mp4',
                         封面=f'素材/{orientation}封面{n}.jpg', 观察点=f'指出第{n}段的观察重点') for n in order])
    return result
