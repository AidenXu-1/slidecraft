"""Local, presenter-controlled layouts for reading, image comparison, and listening."""

from html import escape
import math

from course_pages import IMAGES, local_asset, short_script, step, words, wrap_page


LAYOUTS = {
    'close-read': ('原件细读', '边看原件边讲解其中几处具体内容'),
    'image-compare': ('同图对照', '对照同一张图调整前后的细节'),
    'audio-compare': ('声音对听', '来回试听两段声音并比较具体听点'),
}
RULES = {
    'close-read': '左侧显示完整原件并叠加段落标记，右侧同步切换释文和原句。标题旁可用手写尾题。',
    'image-compare': '左侧标题配手写尾题，右侧两图共用画幅和取景，拖动分界线或直接选看一侧。',
    'audio-compare': '居中标题下可用手写尾题，左侧是场景图，右侧并列试听两段音频，每段只给一个听点。',
}
MOTION = ('标题先淡入，图文与交互区随后轻抬', '整组原地淡出')
AUDIO = {'.mp3', '.wav', '.m4a', '.ogg', '.flac'}


def image(value, base, files, label, fallback, class_name=''):
    if isinstance(value, str):
        value = {'文件': value}
    if not isinstance(value, dict) or set(value) - {'文件', '说明'}:
        raise ValueError(f'{label}填写本地图片路径或文件和说明')
    source = local_asset(value.get('文件'), base, files, IMAGES, label)
    alt = words(value.get('说明'), label + '说明', required=False) or fallback
    extra = f' class="{class_name}"' if class_name else ''
    return f'<img{extra} src="{escape(source)}" alt="{escape(alt)}">', dict(value, 文件=source)


def records(value, label, fields):
    if not isinstance(value, list) or not value:
        raise ValueError(f'{label}至少填写一项')
    for record in value:
        if not isinstance(record, dict) or set(record) - fields:
            raise ValueError(f'{label}每项只填写' + '、'.join(sorted(fields)))
    return value


def percentages(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2 or any(
        type(point) not in (int, float) or not 0 <= point <= 100 for point in value
    ):
        raise ValueError('段落位置填写两个 0 到 100 之间的数字')
    return tuple(value)


def header(row, title):
    script = row.get('手写尾题')
    suffix = ''
    if script is not None:
        suffix = f'<span class="title-writer-note interact-script" lang="en">{escape(short_script(script, "手写尾题"))}</span>'
    heading = '<br>'.join(map(escape, title.splitlines()))
    return f'<header class="interact-header"><h1 data-measure>{heading}</h1>{suffix}</header>'


def close_read(row, title, ident, base, files):
    manuscript, row['原件'] = image(row.get('原件'), base, files, '原件', title + '的手稿原件')
    paragraphs = records(row.get('段落'), '段落', {'标题', '原句', '说明', '位置'})
    markers, tabs, details = [], [], []
    region = f'{ident}-details'
    for index, paragraph in enumerate(paragraphs):
        name = escape(words(paragraph.get('标题'), '段落标题'))
        excerpt = escape(words(paragraph.get('原句'), '原句'))
        annotation = escape(words(paragraph.get('说明'), '段落说明', required=False))
        x, y = percentages(paragraph.get('位置'))
        pressed = 'true' if index == 0 else 'false'
        control = (f'data-deck-control data-reading="{index}" aria-pressed="{pressed}" '
                   f'aria-controls="{region}"')
        markers.append(f'<button type="button" class="interact-marker" {control} '
                       f'style="--pin-x:{x}%;--pin-y:{y}%" aria-label="第 {index+1} 句 · {name}">'
                       f'{index+1:02d}</button>')
        tabs.append(f'<button type="button" {control}>{name}</button>')
        note = f'<p class="interact-annotation" data-measure>{annotation}</p>' if annotation else ''
        inactive = '' if index == 0 else ' aria-hidden="true"'
        details.append(f'<div class="interact-reading-detail" data-reading-detail="{index}"{inactive}>'
                       '<blockquote><span aria-hidden="true">“</span>'
                       f'<p data-measure>{excerpt}</p><span aria-hidden="true">”</span></blockquote>{note}</div>')
    return ('<div class="interact-reading interact-content">'
            f'<figure class="interact-manuscript">{manuscript}{"".join(markers)}</figure>'
            f'<div class="interact-readout"><div id="{region}" class="interact-details" '
            f'aria-live="polite" aria-atomic="true">{"".join(details)}</div>'
            f'<div class="interact-reading-options" role="group" aria-label="选择原件段落">{"".join(tabs)}</div>'
            '</div></div>')


def image_compare(row, title, ident, base, files):
    pair = row.get('对照图')
    if not isinstance(pair, dict) or pair.keys() != {'原图', '调整后'}:
        raise ValueError('对照图填写原图和调整后两张同构图的图片')
    before, original = image(pair['原图'], base, files, '原图', title + '的原图', 'interact-before')
    after, adjusted = image(pair['调整后'], base, files, '调整后', title + '的调整图')
    row['对照图'] = {'原图': original, '调整后': adjusted}
    presets = ''.join(
        f'<button type="button" data-deck-control data-split="{value}" aria-pressed="{pressed}">{name}</button>'
        for value, name, pressed in ((100, '看原图', 'false'), (50, '各一半', 'true'), (0, '看调整后', 'false'))
    )
    return ('<figure class="interact-compare-figure interact-content">'
            f'<div class="interact-comparison">{after}{before}'
            '<span class="interact-before-label" aria-hidden="true">原图</span>'
            '<span class="interact-after-label" aria-hidden="true">调整后</span>'
            '<div class="interact-split" aria-hidden="true"><span>↔</span></div>'
            '<input class="interact-range interact-divider" data-deck-control type="range" '
            'min="0" max="100" value="50" aria-label="拖动分界线比较原图和调整后" aria-valuetext="左侧原图占 50%">'
            f'</div><figcaption class="interact-presets" aria-label="选择比较方式">{presets}</figcaption></figure>')


def wave_markup(value):
    if value is None:
        return '<div class="interact-progress" aria-hidden="true"></div>'
    if not isinstance(value, list) or not value or any(
        type(sample) not in (int, float) or not 0 <= sample <= 1 for sample in value
    ):
        raise ValueError('波形填写一组 0 到 1 之间的数字')
    if len(value) > 100:
        # Show the peaks of equally sized groups, keeping the small graph legible.
        stride = math.ceil(len(value) / 100)
        value = [max(value[index:index+stride]) for index in range(0, len(value), stride)]
    bars = ''.join(f'<i style="--bar:{sample*100:.2f}%"></i>' for sample in value)
    return f'<div class="interact-wave" aria-hidden="true">{bars}</div>'


def audio_compare(row, title, ident, base, files):
    photo, row['主题图'] = image(row.get('主题图'), base, files, '主题图', title + '的声音场景')
    entries = records(row.get('对听'), '对听', {'标题', '听点', '音频', '波形'})
    if len(entries) != 2:
        raise ValueError('声音对听需要恰好两段音频')
    tracks = []
    for entry in entries:
        name = escape(words(entry.get('标题'), '声音标题'))
        note = escape(words(entry.get('听点'), '听点'))
        entry['音频'] = local_asset(entry.get('音频'), base, files, AUDIO, '音频')
        audio = escape(entry['音频'])
        wave = wave_markup(entry.get('波形'))
        tracks.append(f'<article class="interact-track"><h2 data-measure>{name}</h2>'
                      f'<p class="interact-listen-note" data-measure>{note}</p>'
                      '<div class="interact-sound-controls">'
                      f'<button type="button" class="interact-play" data-deck-control aria-label="播放 {name}" '
                      'aria-pressed="false"><span aria-hidden="true"></span></button>'
                      f'<div class="interact-wave-control">{wave}'
                      f'<input type="range" class="interact-range interact-seek" data-deck-control min="0" max="1000" value="0" '
                      f'aria-label="{name}的播放进度" disabled></div>'
                      '<span class="interact-elapsed" aria-hidden="true">0:00 / –:––</span></div>'
                      f'<audio preload="metadata" src="{audio}"></audio></article>')
    source = words(row.get('声音说明'), '声音说明', required=False)
    source_id = f'{ident}-audio-source'
    description = f' aria-describedby="{source_id}"' if source else ''
    source_element = f'<p id="{source_id}" class="interact-audio-source">{escape(source)}</p>' if source else ''
    return ('<div class="interact-listening interact-content">'
            f'<figure class="interact-listening-photo">{photo}</figure>'
            f'<div class="interact-sounds" role="group" aria-label="声音对听"{description}>'
            f'{source_element}{"".join(tracks)}<p class="interact-audio-error" role="alert" hidden></p></div></div>')


def render(layout, row, number, base, files):
    title = words(row.get('标题'), '标题')
    ident = row['标识']
    section = {'close-read': close_read, 'image-compare': image_compare, 'audio-compare': audio_compare}[layout]
    body = f'<div class="interact-body">{header(row, title)}{section(row, title, ident, base, files)}</div>'
    motion = [step('.interact-header', '标题', exit_kind='fade'),
              step('.interact-content', '图文和交互区', delay=85, exit_kind='fade')]
    return wrap_page(layout, title, ident, number, body, {}, motion, MOTION)


def inspect(layout):
    examples = {
        'close-read': {
            '标题': '原件细读主题', '手写尾题': 'Reading Notes',
            '原件': {'文件': '素材/原件.jpg', '说明': '标明原件名称与摘录范围'},
            '段落': [
                {'标题': '解读重点一', '原句': '第一处标记对应的原句', '说明': '解释原句中的关键词。', '位置': [10, 29]},
                {'标题': '解读重点二', '原句': '第二处标记对应的原句', '说明': '指出这一处补充的细节。', '位置': [10, 50]},
                {'标题': '解读重点三', '原句': '第三处标记对应的原句', '说明': '说明与前文的联系。', '位置': [10, 71]},
            ],
        },
        'image-compare': {
            '标题': '对照主题\n关键变化', '手写尾题': 'Before and After',
            '对照图': {'原图': '素材/原图.jpg', '调整后': '素材/调整后.jpg'},
        },
        'audio-compare': {
            '标题': '两段声音的对比重点', '手写尾题': 'Listening Notes', '主题图': '素材/声音场景.jpg',
            '声音说明': '说明声音来源或制作方式',
            '对听': [
                {'标题': '第一段名称', '听点': '指出第一段需要留意的声音。', '音频': '素材/声音一.mp3'},
                {'标题': '第二段名称', '听点': '指出第二段在同一处的变化。', '音频': '素材/声音二.mp3'},
            ],
        },
    }
    name, use = LAYOUTS[layout]
    return {'名称': name, '适用': use, '布局': RULES[layout], '入场': MOTION[0], '离场': MOTION[1],
            '清单示例': {'标识': layout, '版式': layout, **examples[layout]}}
