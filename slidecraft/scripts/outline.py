"""Turn structural outlines into retained, reproducible slide briefs."""
from copy import deepcopy
from pathlib import Path
import json
import math
import re
from decimal import Decimal

import adaptive_pages as adaptive
import chart_variants
import data_layouts as data
import editorial_pages
import legacy_shapes
import point_summary
import relationship_diagram
from course_pages import (
    IMAGES, VIDEOS, SEMANTIC_COVER_TITLE_WIDTH, focus_title_fits, line_count, short_script, text_units, words,
)

PARALLEL_ALIASES={'三条观点':'three-reasons','四问':'four-questions','三条短观点':'three-reasons',
                  '四个问题':'four-questions','四项加行动句':'homepage-check'}
GALLERY_VARIANT = '四图相纸'
GALLERY_NAMES = ('scene-gallery', GALLERY_VARIANT, '四格相纸')
SEMANTIC_SCENES = (None, '封面标题', '关键词与重点')
LIST_NAMES = ('deliverable-list', '纵向清单', '成果清单')
LEGACY_VARIANTS = {
    'media-panel': ('图文样式', {
        GALLERY_VARIANT: 'scene-gallery', '界面讲解': 'demo-explanation',
        '手稿相纸': 'manuscript-gallery', '手稿引文': 'manuscript-quote',
        '参考到成品': 'reference-result', '项目成果': 'featured-project',
        '作品墙': 'works-wall', '引语对读': 'quote-pair',
    }),
    'point-summary': ('要点样式', {'技能总览': 'skills-overview', '技能拆解': 'skills-breakdown'}),
}
GALLERY_SLOTS = [(f'media-{i + 1:02d}', f'text-{3*i + 1:02d}', f'text-{3*i + 2:02d}') for i in range(4)]
SLOT_VARIANTS = legacy_shapes.variant_slots(LEGACY_VARIANTS)
COMMON={'标题','标识','版式','沿用版式','章节','场景','说明','关系','手写尾题','标题字形'}
LIST_OPTIONS = {'页尾', '出处', '起始序号', '重点步骤'}
INTERACTIVE_FIELDS = {
    'close-read': {'原件', '段落'},
    'image-compare': {'对照图'},
    'audio-compare': {'主题图', '对听', '声音说明'},
}
INTERACTIVE_ALIASES = {
    '原件细读': 'close-read', '51': 'close-read',
    '同图对照': 'image-compare', '52': 'image-compare',
    '声音对听': 'audio-compare', '53': 'audio-compare',
}
INTERACTIVE_TRIGGERS = {key: fields - {'主题图'} for key, fields in INTERACTIVE_FIELDS.items()}
FIELDS = {
    'semantic-title-card': {'文字','图片','英文副题','主题色'},
    'deliverable-list': {'成果'} | LIST_OPTIONS,
    'chapter-break': {'章号','强调词','英文副题','重点样式','主题图'},
    'english-signoff': {'落款'},
    'point-summary': {'条目','页尾','页尾重点'},
    'relationship-diagram': {'节点','连线','目标'},
    'chapter-tabs': {'目录','起始章号'},
    'phase-roadmap': {'阶段','重点阶段','起始序号'},
    'screen-gallery': {'手机素材'},
    'video-playlist': {'片单','片单排版','播放器位置'},
    'media-panel': {'图片','正文','图位','要点','起始要点','图文题记','图文间距'},
    'quote-pair': {'引语','英文副题'},
    'ratio-indicators': {'比例指标','重点指标'},
    'data-table': {'表头','行','单位','重点列','列排版','表头配色'},
    'data-chart': {'类别','系列','单位','图形','数值标签'},
    **INTERACTIVE_FIELDS,
}
MATERIALS = {
    '目录': {'目录','起始章号'}, '阶段': {'阶段','重点阶段','起始序号','里程碑样式'}, '维度': {'维度'},
    '条目': {'条目','对齐','页尾','页尾重点','重点步骤','起始序号','里程碑样式'}, '步骤': {'步骤','重点步骤','起始序号','显示标题','里程碑样式'},
    '图片': {'图片','图位','要点','起始要点','图文题记','图文间距'}, '正文': {'正文'}, '手机素材': {'手机素材'},
    '引语': {'引语','英文副题'}, '比例指标': {'比例指标','重点指标'}, '里程碑': {'里程碑','重点节点','节点类型','里程碑样式'},
    '片段': {'片段'}, '片单': {'片单','片单排版','播放器位置'},
    '表头': {'表头','行','单位','重点列','列排版','表头配色'}, '系列': {'类别','系列','单位','图形','数值标签'},
}
ART_FIELDS = {'英文副题', '英文短句', '图文题记', '手写尾题', '落款'}
TIME=re.compile(r'^(?:(?:\d{4}[-/.年])?\d{1,2}(?:月|[-/.]\d{1,2}日?)?|\d{4}(?:年|[-/]\d{1,2})|(?:\d{4}\s*)?Q[1-4]|第[一二三四五六七八九十\d]+[周季天]|周[一二三四五六日天])$',re.I)
NUMBER=re.compile(r'^[+-]?(?:0|[1-9]\d*)(?:\.\d+)?$')


def temporal(labels):
    return (len(labels)>1 and all(isinstance(x,str) and (TIME.fullmatch(x) or re.fullmatch(r'[一二三四五六七八九十]{1,2}月',x)) for x in labels)
            and any(re.search(r'[月周年季天日Q./-]|\d{4}',x,re.I) for x in labels))


def from_table(row):
    headers,rows=data.table_values(row)
    if len(headers)<2 or '重点列' in row or '列排版' in row or '表头配色' in row:
        return row
    labels=[str(r[0]) for r in rows]
    relation=row.get('关系')
    if relation not in (None,'趋势','数值比较') and relation not in chart_variants.LIMITS:
        return row
    heading_parts=[re.fullmatch(r'(.*?)[（(]([^()（）]+)[）)]',h) for h in headers[1:]]
    units={part[2] if part else row.get('单位','') for part in heading_parts}
    if len(units)!=1:
        return row
    if relation is None and len(headers)>2 and not any(units):
        return row
    if relation is None and not temporal(labels) and not any(units):
        return row
    series=[]
    for i,h in enumerate(headers[1:],1):
        values=[]
        for r in rows:
            v=r[i]
            if isinstance(v,str) and NUMBER.fullmatch(v):
                parsed=float(v) if '.' in v else int(v)
                # Keep the original precision and explicit signs in a value table.
                if Decimal(str(parsed)) != Decimal(v) or data.formatted(Decimal(str(parsed))) != v:
                    return row
                v=parsed
            if type(v) not in (int,float) or (isinstance(v,float) and not math.isfinite(v)):
                return row
            values.append(v)
        series.append({'名称':heading_parts[i-1][1] if heading_parts[i-1] else h,'数值':values})
    result={k:v for k,v in row.items() if k not in ('表头','行')}
    result.update(版式='data-chart',类别=labels,系列=series,单位=units.pop(),
                  图形='折线' if row.get('关系')=='趋势' or temporal(labels) else '柱图')
    if relation in chart_variants.LIMITS:
        result['图形'] = relation
    return result


def list_page(row, entries, *, consumed=None):
    if consumed is not None:
        extra = set(row) - COMMON - LIST_OPTIONS - consumed
        if extra:
            raise ValueError('清单无法安放这些字段，请另排或核对写法：' + '、'.join(sorted(extra)))
    group = adaptive.items(entries)
    fields = {k:v for k,v in row.items() if k in COMMON or k in LIST_OPTIONS}
    return dict(fields, 版式='deliverable-list', 成果=group)


def phone_page(row):
    sources = set(row) & {'手机素材', '素材', '图片'}
    extra = set(row) - COMMON - sources - {'文字'}
    if extra:
        raise ValueError('三部手机无法安放这些字段：'+'、'.join(sorted(extra)))
    if len(sources) != 1:
        raise ValueError('三部手机请用「手机素材」「素材」「图片」其中一种填写')
    raw = row[next(iter(sources))]
    if isinstance(raw,dict):
        keys = [f'media-{n:02d}' for n in range(1,4)]
        if set(raw)!=set(keys):
            raise ValueError('三个手机位置依次填写 media-01、media-02、media-03')
        raw = [raw[k] for k in keys]
    if not isinstance(raw,list):
        raise ValueError('请依次填写三个手机素材')
    texts = row.get('文字',{})
    if not isinstance(texts,dict) or set(texts)-{'text-02','text-03','text-04','text-05'}:
        raise ValueError('旧界面页需要副题和三条图注')
    entries = []
    for index,item in enumerate(raw):
        if not isinstance(item,(dict,str)):
            raise ValueError('手机素材需要文件路径')
        item = {'文件':item} if isinstance(item,str) else dict(item)
        if '文件' not in item:
            key = '视频' if '视频' in item else '图片'
            if key in item:item['文件'] = item.pop(key)
        caption = texts.get(f'text-{index+3:02d}')
        if caption: item.setdefault('图注',caption)
        entries.append(item)
    fields = {k:v for k,v in row.items() if k in COMMON}
    if texts.get('text-02'): fields.setdefault('说明',texts['text-02'])
    return dict(fields,版式='screen-gallery',手机素材=entries)


def gallery_page(row):
    """Review the four original portrait-card slots before choosing their layout."""
    field = '素材' if '素材' in row else '图片'
    if field == '素材' and '图片' in row:
        raise ValueError('四格相纸请统一填写「素材」或「图片」')
    materials, labels = row.get(field), row.get('文字')
    positions = GALLERY_SLOTS
    if not isinstance(materials, dict) or not isinstance(labels, dict):
        return None
    check_positions(GALLERY_VARIANT, labels, materials)
    if field == '素材':
        normalized = {}
        for key, _, _ in positions:
            value = materials[key]
            entry = {'文件': value} if isinstance(value, str) else value
            if not isinstance(entry, dict) or set(entry) - {'文件', '封面', '说明', '适配', '取景'}:
                raise ValueError('相纸素材填写文件，可附封面、说明、适配和取景')
            filename = words(entry.get('文件'), f'{key} 素材文件')
            extension = Path(filename).suffix.lower()
            if extension not in IMAGES | VIDEOS:
                raise ValueError(f'{key} 素材须为图片或视频')
            if '封面' in entry and extension not in VIDEOS:
                raise ValueError(f'{key} 只有视频可填写封面')
            normalized[key] = dict(entry, 文件=filename)
        materials = normalized
    if set(row) <= COMMON | {field, '文字', '图文样式'} and not row.get('说明') and all(
            line_count(words(labels[heading], '相纸标签'), 4) <= 1 for _, heading, _ in positions):
        return dict(row, 版式='media-panel', 图文样式=GALLERY_VARIANT, **{field: materials})
    raise ValueError('四格相纸每格用一行标题和英文签注，请缩短文字或把页级说明另排')


def cover_page(row):
    photo = row['主题图']
    title = words(row.get('标题'), '封面标题')
    use_script = '英文副题' in row
    lead = words(row.get('说明'), '封面说明', required=False)
    if lead:
        raise ValueError('封面题签只用英文副题，详细说明请放在导入页')
    subtitle = short_script(row['英文副题'], '英文副题') if use_script else lead
    result = {key: value for key, value in row.items() if key != '主题图'}
    if use_script:
        result['英文副题'] = subtitle
    title_width = SEMANTIC_COVER_TITLE_WIDTH if row.get('场景') == '封面标题' else 8
    if line_count(title, title_width) == 1 and line_count(subtitle, 22) <= 1:
        return dict(result,版式='semantic-title-card',文字={'text-02': subtitle},图片={'media-01': photo})
    if use_script:
        raise ValueError('封面需要在一行内放下标题和手写题签，请缩短标题或英文副题')
    return dict(result,版式='media-panel',图片=[photo])


def legacy_variant(row):
    config = LEGACY_VARIANTS.get(row.get('版式'))
    return config[1].get(row.get(config[0])) if config else None


def check_positions(name, texts, images):
    _, text_slots, image_slots = SLOT_VARIANTS[name]
    problems = []
    for kind, required, supplied in (('文字', text_slots, texts.keys()), ('素材', image_slots, images.keys())):
        if required - supplied:
            problems.append('缺少' + kind + ' ' + '、'.join(sorted(required - supplied)))
        if supplied - required:
            problems.append('未安排的' + kind + ' ' + '、'.join(sorted(supplied - required)))
    if problems:
        layout = 'point-summary' if name in LEGACY_VARIANTS['point-summary'][1] else 'media-panel'
        label = '四格相纸' if name == GALLERY_VARIANT else name
        raise ValueError(f'「{label}」' + '，'.join(problems) + f'。请用 --inspect {layout} 查看填法')


def auto_variant(row, preferred):
    scene = row.get('场景')
    if scene in (None, '对比展示') and preferred in (None, 'media-panel', '自由图文', 'quote-pair', '引语对读'):
        quotes = row.get('引语')
        if isinstance(quotes, list) and len(quotes) >= 2 and set(row) <= COMMON | FIELDS['quote-pair']:
            return '引语对读'
    if (scene in (None, '图片与图文展示', '关键词与重点')
            and preferred in (None, 'media-panel', '自由图文', 'manuscript-quote', '手稿引文')
            and {'手稿', '引文'} <= row.keys() and set(row) <= COMMON | {'手稿', '引文', '出处'}):
        return '手稿引文'
    texts, images = row.get('文字'), row.get('图片')
    if not isinstance(texts, dict) or not isinstance(images, dict):
        return None
    # Numbered text and image positions alone are ambiguous. Match the entire set.
    for name, (uses, text_slots, image_slots) in SLOT_VARIANTS.items():
        if (scene is not None and scene not in uses) or texts.keys() != text_slots or images.keys() != image_slots:
            continue
        points = name in LEGACY_VARIANTS['point-summary'][1]
        layout, alias = ('point-summary', '横排要点') if points else ('media-panel', '自由图文')
        legacy = LEGACY_VARIANTS[layout][1][name]
        if preferred in (None, layout, alias, name, legacy):
            return name
    return None


def manuscript_to_media(row):
    image = {'文件': row['手稿'].get('文件'), '说明': row['手稿'].get('说明', '手稿局部')}
    if row.get('出处'):
        image['图注'] = row['出处']
    return dict({k: v for k, v in row.items() if k in COMMON}, 版式='media-panel', 图片=[image], 正文=row['引文'])


def choose(row):
    r=dict(row)
    name=r.get('版式')
    if '来源' in r and any(k in r for k in ('正文','条目','步骤','成果')):
        if '出处' in r and r['出处'] != r['来源']:
            raise ValueError('「来源」和「出处」内容不同，请核对原文')
        r['出处'] = r.pop('来源')
    if name in LIST_NAMES:
        r['版式'] = name = 'deliverable-list'
    preferred = r.pop('沿用版式', None)
    auto = name in (None, '自动')
    scene = r.get('场景')
    candidate = preferred if auto else name
    key = str(candidate)
    chosen = INTERACTIVE_ALIASES.get(key.lstrip('0') if key.isdecimal() else key, candidate)
    matching = [key for key, fields in INTERACTIVE_TRIGGERS.items() if fields.intersection(r)]
    if chosen in INTERACTIVE_FIELDS or matching:
        if len(matching) > 1:
            raise ValueError('原件、图片对照和声音对听请分别排页')
        if chosen is None and matching:
            chosen = matching[0]
        if chosen not in INTERACTIVE_FIELDS or (matching and matching[0] != chosen):
            raise ValueError('按材料选择「原件细读」「同图对照」或「声音对听」')
        if words(r.pop('说明', None), '说明', required=False):
            raise ValueError('互动样式用段落解读、对照画面或听点承载说明')
        return dict(r, 版式=chosen)
    if '重点样式' in r:
        if r['重点样式'] != '海报' or (not auto and str(name).lstrip('0') not in ('chapter-break', '章节过渡', '30')):
            raise ValueError('章节过渡版式的重点样式可填写「海报」')
        return dict(r, 版式='chapter-break')
    if name in ('semantic-title-card', '语义关键词卡') and '主题图' in r and set(r) <= COMMON | {'主题图', '英文副题', '主题色'}:
        return cover_page(dict(r, 场景=scene or '封面标题'))
    if auto and scene in SEMANTIC_SCENES:
        keyword_card = preferred in (None, 'semantic-title-card', '语义关键词卡')
        if '主题图' in r and set(r) <= COMMON | {'主题图', '英文副题'}:
            if preferred in ('media-panel', '自由图文'):
                if '英文副题' in r:
                    raise ValueError('带主题图和手写英文副题的封面请使用语义关键词卡')
                return dict({k: v for k, v in r.items() if k != '主题图'}, 版式='media-panel', 图片=[r['主题图']])
            if keyword_card and (scene or preferred):
                return cover_page(r)
        if keyword_card and (scene or preferred) and set(r) <= (COMMON - {'说明'}) | {'文字', '图片', '英文副题'}:
            texts, images = r.get('文字'), r.get('图片')
            if isinstance(texts, dict) and isinstance(images, dict) and texts.keys() == {'text-02'} and images.keys() == {'media-01'}:
                stored = r.pop('文字')['text-02']
                if '英文副题' in r:
                    if stored != r['英文副题']:
                        raise ValueError('封面清单中的英文副题与题签文字不一致')
                else:
                    if stored:
                        r['英文副题'] = stored
                r['主题图'] = r.pop('图片')['media-01']
                return cover_page(r)
    title_only = set(r) <= COMMON | {'章号','强调词','英文副题'}
    if (auto and preferred is None and scene in ('关键词与重点', '总结与收尾') and title_only
            and not any(r.get(k) for k in ('章号','手写尾题','标题字形','说明'))
            and focus_title_fits(words(r.get('标题'), '标题'))):
        return dict(r, 版式='chapter-break', 重点样式='海报')
    if auto and scene == '章节过渡' and title_only:
        number = r.get('章号')
        if isinstance(number, str) and re.fullmatch(r'[0-9０-９]{1,3}', number):
            r['章号'] = number.zfill(2)
            r.setdefault('标题字形', '猴尊宋体')
        return dict(r,版式='chapter-break')
    if auto and not {'图文样式', '要点样式'}.intersection(r):
        variant = auto_variant(r, preferred)
        if variant:
            field = '要点样式' if variant in LEGACY_VARIANTS['point-summary'][1] else '图文样式'
            r[field] = variant
        elif isinstance(r.get('文字'), dict) and isinstance(r.get('图片'), dict):
            # Only suggest a correction when a single position differs. Never drop unmatched material.
            close = [key for key, (uses, texts, images) in SLOT_VARIANTS.items()
                     if (scene is None or scene in uses)
                     and len(texts ^ r['文字'].keys()) + len(images ^ r['图片'].keys()) == 1]
            if len(close) == 1:
                check_positions(close[0], r['文字'], r['图片'])
            raise ValueError('文字和图片的位置与当前场景不匹配，请用 --inspect media-panel 或 --inspect point-summary 核对')
    if r.get('图文样式') == '四格相纸':
        r['图文样式'] = GALLERY_VARIANT
    for layout, aliases in (('media-panel', ('自由图文','41')), ('point-summary', ('横排要点','49'))):
        field, variants = LEGACY_VARIANTS[layout]
        if field not in r:
            continue
        value = r[field]
        if not (auto or str(name) in (layout, *aliases)) or not isinstance(value, str) or value not in variants:
            raise ValueError(f'{field}可填写「'+'」或「'.join(variants)+'」')
        if value == GALLERY_VARIANT:
            gallery = gallery_page(r)
            if gallery is None:
                raise ValueError('四格相纸需要按位置填写素材和文字')
            return gallery
        if value == '引语对读':
            if set(r) - COMMON - {field, *FIELDS['quote-pair']}:
                raise ValueError('引语对读可填写标题、英文副题及带出处的原话')
            if '英文副题' in r:
                r['英文副题'] = short_script(r['英文副题'], '英文副题', dotted=True)
            return dict(r, 版式=layout)
        if value == '手稿引文':
            if set(r) - COMMON - {field, '手稿', '引文', '出处'} or not isinstance(r.get('手稿'), dict):
                raise ValueError('手稿引文可填写手稿文件、图片说明、引文和出处')
            title = words(r.get('标题'), '标题')
            quote = words(r.get('引文'), '引文')
            source = words(r.get('出处'), '出处', required=False)
            if (r.get('说明') or line_count(title, 9) > 2 or line_count(quote, 13) > 6
                    or line_count(source, 24) > 2):
                return manuscript_to_media(r)
            return dict(r, 版式=layout, 引文=quote)
        fields = (COMMON - {'说明'}) | {field, '文字', '图片'}
        if value == '界面讲解':
            fields.add('短词用途')
        if set(r) - fields or not all(isinstance(r.get(key), dict) for key in ('文字','图片')):
            raise ValueError(f'「{value}」需要按位置填写图片和文字')
        if value in SLOT_VARIANTS:
            check_positions(value, r['文字'], r['图片'])
        return dict(r,版式=layout)
    if auto and (preferred in GALLERY_NAMES or
                 ('素材' in r and '文字' in r and preferred in (None, 'media-panel', '自由图文')
                  and scene in (None, '图片与图文展示', '视频展示'))):
        gallery = gallery_page(r)
        if gallery is not None:
            return gallery
    if (auto and preferred in ('data-table', '通用比较表') and {'表头','行'} <= r.keys() and
            r.get('关系') != '趋势' and set(r) <= COMMON | FIELDS['data-table']):
        return dict(r,版式='data-table')
    if (auto and preferred == 'media-panel' and '图片' in r and
            set(r) <= COMMON | FIELDS['media-panel']):
        return dict(r,版式='media-panel')
    # A retained list wins over the short-point default. Keep the existing
    # pagination path so continued pages still carry numbering and emphasis.
    if name == 'deliverable-list' or (auto and preferred in LIST_NAMES):
        sources = [key for key in ('条目', '步骤', '成果', '正文') if key in r]
        if len(sources) > 1:
            raise ValueError('纵向清单请用「条目」「步骤」「成果」「正文」其中一种填写')
        if sources and set(r) <= COMMON | {sources[0]} | LIST_OPTIONS:
            key = sources[0]
            entries = r[key]
            if key == '正文':
                entries = [{'说明':p} for p in (entries if isinstance(entries,list) else [entries])]
            return list_page(r, entries)
    if name in ('横排要点','49'):
        return dict(r,版式='point-summary')
    if name in ('关系图','50') or (auto and ('节点' in r or '连线' in r and '左侧' not in r)):
        return dict(r,版式='relationship-diagram')
    points = r.get('条目')
    short_comparison = scene == '对比展示' and isinstance(points, list) and len(points) == 2
    prefer_points = preferred in ('point-summary', '横排要点')
    if (auto and (prefer_points or scene in ('要点汇总','总结与收尾') or short_comparison) and '条目' in r
            and r.get('关系') in (None, '并列') and set(r) <= COMMON | FIELDS['point-summary']):
        return dict(r,版式='point-summary')
    if auto and scene == '总结与收尾' and '落款' in r and set(r) <= COMMON | {'落款'}:
        if r.get('说明'):
            raise ValueError('英文落款页使用中文主标题和手写英文落款，补充说明请另排')
        return dict(r,版式='english-signoff')
    if auto and '步骤' in r and set(r) <= COMMON | {'步骤','起始序号','重点步骤','里程碑样式'}:
        return dict(r,版式='project-milestones')
    if (auto and '条目' in r and r.get('关系') == '顺序' and
            set(r) <= COMMON | {'条目','起始序号','重点步骤','里程碑样式'}):
        r['步骤'] = r.pop('条目')
        return dict(r,版式='project-milestones')
    if auto and scene == '对比展示' and '表头' in r:
        r.setdefault('关系','查值')
    if '里程碑' in r and (auto or str(name) in ('交错里程碑','project-milestones','29')):
        if auto and r.get('节点类型') not in ('时长', '序号'):
            r.setdefault('里程碑样式', '卡片')
        return dict(r,版式='project-milestones')
    numeric_adaptive = {'43':'data-chart', '45':'quote-pair', '46':'ratio-indicators', '47':'chapter-tabs', '48':'phase-roadmap'}
    if str(name) in numeric_adaptive:
        name = numeric_adaptive[str(name)]
        r['版式'] = name
    if str(name) in ('screen-gallery','三张界面','三部手机教学','21') or (auto and '手机素材' in r):
        if isinstance(r.get('图片'),list) and len(r['图片']) != 3 and '手机素材' not in r:
            return dict(r,版式='media-panel')
        return phone_page(r)
    if str(name) in ('parallel-items','弹性并列项','40'):
        return list_page(r,r.get('条目'),consumed={'条目','对齐'})
    if str(name).lstrip('0') in ('three-checks','三项检查','5'):
        group = r.get('条目')
        if group is None:
            group = legacy_shapes.resize_list(r,'three-checks',force=True)
        return list_page(r,group,consumed={'条目'})
    if str(name).lstrip('0') in ('topic-map','四栏案例','6') or (auto and '维度' in r):
        if set(r)-COMMON-{'维度','条目','文字'}:
            raise ValueError('请将维度以外的材料另排')
        group = r.get('维度',r.get('条目'))
        if group is None:
            group = legacy_shapes.resize_list(r,'topic-map',force=True)
        return list_page(r,group)
    if str(name).lstrip('0') in ('timed-list','片单时长','35') or (auto and '片段' in r):
        group = r.get('片段')
        if set(r)-COMMON-{'片段'} or not isinstance(group,list) or not group:
            raise ValueError('采集记录需要片段标题和秒数')
        records = []
        for entry in group:
            if not isinstance(entry,dict) or set(entry)-{'标题','秒数'}:
                raise ValueError('每个片段填写标题和秒数')
            seconds = entry.get('秒数')
            if type(seconds) is not int or seconds <= 0:
                raise ValueError('片段秒数填写正整数')
            records.append([words(entry.get('标题'),'片段标题'),seconds])
        fields = {k:v for k,v in r.items() if k in COMMON}
        return dict(fields,版式='data-table',表头=['片段','时长（秒）'],行=records)
    if str(name) in ('role-handoff', '三方关系', '38') or (auto and '左侧' in r and '右侧' in r):
        links = r.get('连线')
        if not isinstance(links, list) or len(links) != 2:
            raise ValueError('请填写两项交接内容')
        records = []
        for i, side in enumerate(('左侧','中间','右侧')):
            actor = r.get(side)
            if not isinstance(actor, dict):
                raise ValueError(f'请填写{side}角色')
            title = words(actor.get('标题'), '角色名称')
            alias = words(actor.get('标签'), '别名', required=False)
            notes = [words(actor.get('说明'), '职责', required=False)]
            materials = actor.get('条目', [])
            if not isinstance(materials, list):
                raise ValueError('角色材料应为列表')
            notes.extend(words(v, '材料') for v in materials)
            records.append([f'{title}（{alias}）' if alias else title, '\n'.join(filter(None, notes)),
                            words(links[i], '交接内容') if i < 2 else ''])
        return dict({k:v for k,v in r.items() if k in COMMON}, 版式='data-table',
                    表头=['角色','职责与材料','交给下一方'], 行=records)
    if (str(name) in ('process-flow','横向流程','流程箭头','流程镜头','39') or
            (auto and ('步骤' in r or ('条目' in r and r.get('关系') == '顺序')))):
        key = '步骤' if '步骤' in r else '条目'
        return list_page(r, r.get(key), consumed={key})
    if str(name) in ('command-cards','操作命令','34'):
        entries=r.pop('步骤',None)
        if not isinstance(entries,list) or not entries or any(not isinstance(e,dict) for e in entries):
            raise ValueError('原操作步骤需要动作和命令')
        return list_page(r,[{'标题':words(e.get('动作'),'动作'),'说明':words(e.get('命令'),'命令')} for e in entries],
                         consumed=set())
    if str(name) in ('shared-topics','共用题材','共用题材 · 纸卡索引','32') or (auto and '题材' in r):
        channels, groups = r.get('渠道', []), r.get('题材')
        if not isinstance(channels,list) or not isinstance(groups,list) or not groups:
            raise ValueError('请填写题材分组，渠道可按需填写')
        records = []
        for g in groups:
            if not isinstance(g,dict) or not isinstance(g.get('条目'),list) or not g['条目']:
                raise ValueError('每组题材需要组名和条目')
            records.append({'标题':words(g.get('组名'),'组名'), '说明':'\n'.join(words(v,'题材') for v in g['条目'])})
        if channels:
            foot = words(r.get('页尾'), '页尾', required=False)
            channel_note = '共同渠道　'+'、'.join(words(v,'渠道') for v in channels)
            r['页尾'] = '\n'.join(filter(None,(foot,channel_note)))
        return list_page(r,records,consumed={'题材','渠道'})
    if str(name).lstrip('0') in ('2','44') or name in (
            'chapter-index','chapter-index-grid','章节目录','四栏目录','单排目录','双排目录'):
        return dict(r,版式='chapter-tabs')
    if auto and '目录' in r:
        return dict(r,版式='chapter-tabs')
    if auto and '阶段' in r:
        return dict(r,版式='project-milestones')
    for key,(label,_) in adaptive.LAYOUTS.items():
        if name==label:
            r['版式']=key
            name=key
            break
    canonical=PARALLEL_ALIASES.get(name,name)
    if canonical in adaptive.PRESETS:
        group=r.get('条目')
        if group is None and '文字' in r:
            group=legacy_shapes.resize_list(r,canonical)
        if group is None and isinstance(r.get('观点'),list):
            viewpoints = r['观点']
            if len(viewpoints)!=3 or name!='三条观点' or adaptive.reading_layout(adaptive.items(viewpoints),r):
                group=r.pop('观点')
        if group is None and '问答' in r and isinstance(r['问答'],list):
            pairs=[{'标题':x['问'],'说明':x['答']} for x in r['问答']]
            if len(pairs)!=4 or name!='四问' or adaptive.reading_layout(pairs,r):
                r.pop('问答');group=pairs
        if group is not None:
            return list_page(r,group)
    elif name in ('team-large','team-grid','scene-gallery','profile-example') and isinstance(r.get('图片'),list):
        r['版式']='media-panel'
    elif name in ('team-large','team-grid'):
        legacy_shapes.resize_people(r,3 if name=='team-large' else 6)
    elif name=='research-evidence' and '表头' in r:
        r['版式']='data-table'
    elif name=='research-evidence':
        legacy_shapes.resize_evidence(r)
    if r.get('版式') not in (None,'自动'):
        return r
    if '表头' in r or '行' in r:
        r['版式']='data-table'
        return from_table(r)
    if '比例指标' in r:r['版式']='ratio-indicators'
    elif '引语' in r:
        if set(r)-COMMON-{'引语','英文副题'}:
            raise ValueError('引语页可填写标题、说明、副题及带出处的原话')
        if '英文副题' in r:
            return dict(r, 版式='quote-pair')
        sources = editorial_pages.records(r, '引语', {'原话', '出处'})
        entries = [{'标题': words(item.get('出处'), '引语出处', required=False),
                    '说明': words(item.get('原话'), '原话')} for item in sources]
        return list_page(r, entries)
    elif '系列' in r or '类别' in r:r['版式']='data-chart'
    elif '片单' in r:
        r['版式'] = 'video-playlist'
        r.setdefault('片单排版', '均衡')
    elif '图片' in r:r['版式']='media-panel'
    elif '手稿' in r and '引文' in r:
        if set(r)-COMMON-{'手稿','引文','出处'} or not isinstance(r['手稿'], dict):
            raise ValueError('手稿页可填写手稿文件、图片说明、引文和出处')
        return manuscript_to_media(r)
    elif '成果' in r:r['版式']='deliverable-list'
    elif '条目' in r or '正文' in r:
        if '正文' in r:
            if '条目' in r:raise ValueError('正文与条目请按讲述顺序分别整理')
            body = r['正文']
            return list_page(r,[{'说明':p} for p in (body if isinstance(body,list) else [body])],
                             consumed={'正文'})
        group = adaptive.items(r['条目'])
        if (r.get('关系') in (None, '并列') and set(r) <= COMMON | FIELDS['point-summary']
                and point_summary.fits(group)):
            return dict(r,版式='point-summary',条目=group)
        return list_page(r,group,consumed={'条目','页尾重点','对齐'})
    elif title_only:r['版式']='chapter-break'
    else:raise ValueError('这页含有未识别的内容，请选择保留这些材料的版式')
    return r


def material_blocks(row):
    """Preserve distinct materials that share an outline heading, in source order."""
    layout = row.get('版式')
    if (layout in (None,'自动','自由图文','media-panel') and '图片' in row and '条目' in row and
            '要点' not in row and not {'页尾','重点步骤','对齐'}.intersection(row)):
        images = row['图片']
        if isinstance(images,(str,dict)) or (isinstance(images,list) and len(images)==1):
            row=dict(row)
            row['要点']=row.pop('条目')
    if (layout not in (None,'自动') or '要点样式' in row or '图文样式' in row
            or any(fields.intersection(row) for fields in INTERACTIVE_TRIGGERS.values())):
        yield row
        return
    kinds = [key for key in row if key in MATERIALS]
    combined = '图片' in kinds and '正文' in kinds
    if combined:
        kinds.remove('正文')
    if len(kinds)<2:
        yield row
        return
    keep = COMMON.union(*(MATERIALS[k] for k in kinds))
    if combined:
        keep.add('正文')
    if set(row)-keep:
        raise ValueError('同页材料中有未识别字段：'+'、'.join(sorted(set(row)-keep)))
    for i,kind in enumerate(kinds):
        fields=COMMON | MATERIALS[kind]
        if combined and kind=='图片':
            fields.add('正文')
        part={k:v for k,v in row.items() if k in fields}
        if i:
            part.pop('说明',None)
        yield part


def batches(seq,maximum,accept=lambda chunk: True):
    batch=[]
    for item in seq:
        if batch and (len(batch)>=maximum or not accept(batch+[item])):
            yield batch
            batch=[]
        if not batch and not accept([item]):
            raise ValueError('单项文字超出一页的可读空间，请按原文分段')
        batch.append(item)
    if batch:yield batch


def list_fits(items):
    # Right column of the numbered list, including padding, title, details and examples.
    height = sum(52 + line_count(x.get('标题',''),22)*50 +
                 sum(7+line_count(x[k],32)*41 for k in ('说明','例子') if x.get(k)) for x in items)
    return height <= 850


def sequence_pages(row):
    field = '阶段' if '阶段' in row else '步骤'
    focus_field = '重点阶段' if field == '阶段' else '重点步骤'
    if set(row) - COMMON - {field, focus_field, '起始序号', '里程碑样式'}:
        raise ValueError(f'顺序时间轴可填写{field}、起始序号、{focus_field}和里程碑样式')
    entries = adaptive.items(row[field])
    start = row.get('起始序号', 1)
    focus = row.get(focus_field)
    if type(start) is not int or start < 1:
        raise ValueError('起始序号填写正整数')
    if focus is not None and (type(focus) is not int or not 1 <= focus <= len(entries)):
        raise ValueError(f'{focus_field}填写实际序号')
    has_details = any(entry.get('说明') or entry.get('例子') for entry in entries)
    if all(entry['标题'] for entry in entries) and (not has_details or row.get('里程碑样式') == '卡片'):
        suffix = '阶段' if field == '阶段' else '步'
        nodes = []
        for index, entry in enumerate(entries, start):
            node = {'时间': f'第 {index:02d} {suffix}', '事件': entry['标题']}
            details = [entry[key] for key in ('说明','例子') if entry.get(key)]
            if details:
                node['成果'] = '\n'.join(details)
            nodes.append(node)
        timeline = {key: value for key, value in row.items() if key in COMMON}
        timeline.update(节点类型='序号', 里程碑=nodes)
        if '里程碑样式' in row:
            timeline['里程碑样式'] = row['里程碑样式']
        if focus is not None:
            timeline['重点节点'] = focus
        pages = list(editorial_pages.milestone_pages(timeline))
        if all(page['版式'] == 'project-milestones' for page in pages):
            yield from pages
            return
    list_row = dict(row, 起始序号=start)
    if focus is not None:
        list_row['重点步骤'] = focus
    yield from pages_for(list_page(list_row, entries))


def fit_item(item):
    """Keep a single long entry readable, preserving its text in order."""
    if list_fits([item]):
        yield item
        return
    remaining={k:v for k,v in item.items() if v}
    while remaining:
        part={'标题':''}
        for field in ('标题','说明','例子'):
            if field not in remaining:
                continue
            value=remaining[field]
            if list_fits([dict(part,**{field:value})]):
                part[field]=remaining.pop(field)
                continue
            lo,hi=0,len(value)
            while lo<hi:
                mid=(lo+hi+1)//2
                if list_fits([dict(part,**{field:value[:mid]})]):
                    lo=mid
                else:
                    hi=mid-1
            if lo:
                # Prefer ending a continuation at a sentence or phrase boundary.
                edges=[m.end() for m in re.finditer(r'[。！？；，、\n.!?;,\s]',value[:lo]) if m.end()>=lo*.55]
                stop=edges[-1] if edges else lo
                part[field]=value[:stop]
                remaining[field]=value[stop:]
            break
        if not any(part.values()):
            raise ValueError('标题、引言或页尾占满了画面，请将这些文字按原意分到下一页')
        yield part


def pages_for(r):
    layout=r['版式']
    if layout == 'project-milestones' and r.get('里程碑样式') == '卡片':
        r = dict(r)
        r.setdefault('标题字形', '寒蝉端黑宋')
    variant = legacy_variant(r)
    if variant == 'quote-pair':
        yield from editorial_pages.quote_pages(r)
        return
    if variant:
        yield r
        return
    if layout in FIELDS:
        extra=set(r)-COMMON-FIELDS[layout]
        if extra:
            raise ValueError('这个版式无法安放这些字段：'+'、'.join(sorted(extra)))
    if layout=='point-summary':
        entries = adaptive.items(r.get('条目'))
        if '页尾重点' in r and words(r['页尾重点'], '页尾重点') not in words(r.get('页尾'), '页尾'):
            raise ValueError('页尾重点须为页尾原文中的连续文字')
        page_words_fit = (
            line_count(r.get('标题', ''), 19) <= 2
            and line_count(r.get('说明', ''), 39) <= 2
            and line_count(r.get('页尾', ''), 39) <= 2
        )
        if page_words_fit and point_summary.fits(entries):
            yield dict(r,条目=entries)
        else:
            yield from pages_for(list_page(r, entries))
    elif layout=='relationship-diagram':
        yield relationship_diagram.validate(r)
    elif layout=='quote-pair':
        yield from editorial_pages.quote_pages(r)
    elif layout=='ratio-indicators':
        chosen=editorial_pages.ratio_page(r)
        if chosen['版式']=='data-table':
            yield from data.table_parts(chosen)
        else:
            yield chosen
    elif layout == 'project-milestones' and ('步骤' in r or '阶段' in r):
        yield from sequence_pages(r)
    elif layout=='project-milestones' and '里程碑' in r:
        if set(r)-COMMON-MATERIALS['里程碑'] or r.get('节点类型') not in (None, '序号', '时长'):
            raise ValueError('时间轴请用时间、事件和成果填写各节点')
        for part in editorial_pages.milestone_pages(r):
            if part['版式']=='deliverable-list':
                yield from pages_for(part)
            else:
                yield part
    elif layout=='chapter-tabs':
        yield from editorial_pages.directory_pages(r)
    elif layout=='phase-roadmap':
        entries = adaptive.items(r.get('阶段'))
        start = r.get('起始序号',1)
        focus = r.get('重点阶段')
        if type(start) is not int or start < 1:
            raise ValueError('起始序号填写正整数')
        if focus is not None and (type(focus) is not int or not 1<=focus<=len(entries)):
            raise ValueError('重点阶段填写实际阶段序号')
        if any(not item['标题'] or line_count(item['标题'],8)>2 or
               sum(line_count(item.get(k,''),9) for k in ('说明','例子'))>3 for item in entries):
            fallback = dict(r,起始序号=start)
            if focus:
                fallback['重点步骤'] = focus
            yield from pages_for(list_page(fallback,entries))
        else:
            for index,chunk in editorial_pages.balanced_groups(entries,4):
                page = dict(r,阶段=chunk,起始序号=start+index)
                page.pop('重点阶段',None)
                if focus and index<focus<=index+len(chunk):
                    page['重点阶段'] = focus-index
                yield page
    elif layout=='media-panel':
        imgs=r.get('图片')
        if isinstance(imgs,(str,dict)):imgs=[imgs]
        if not isinstance(imgs,list) or not imgs:raise ValueError('自由图文需要图片')
        body=r.get('正文',[])
        paragraphs=[words(p,'图旁正文') for p in (body if isinstance(body,list) else [body])]
        if r.get('图位','左') not in ('左','右'):
            raise ValueError('图位填写左或右')
        if '图文题记' in r:
            r['图文题记'] = short_script(r['图文题记'], '图文题记')
            if len(imgs) != 1 or '要点' in r:
                raise ValueError('图文题记用于单图配正文')
            words(r.get('标题'), '图文题记的主标题')
        wide_gap = r.get('图文间距') == '宽'
        if '图文间距' in r and (not wide_gap or '要点' not in r):
            raise ValueError('单图配编号要点可将图文间距填为「宽」')
        side_height=sum(line_count(p,15)*63+20 for p in paragraphs)
        space=848-line_count(r.get('标题',''),9)*98-line_count(r.get('说明',''),19)*48
        if r.get('图文题记'):
            space -= 104
        if '要点' in r:
            entries=adaptive.items(r['要点'])
            start=r.get('起始要点',1)
            if type(start) is not int or start<1:
                raise ValueError('起始要点填写正整数')
            title_width, detail_width = (12, 17) if wide_gap else (14, 19)
            def fit_notes(chunk):
                height=sum(42+line_count(e['标题'],title_width)*51+
                           sum(line_count(e.get(k,''),detail_width)*40 for k in ('说明','例子')) for e in chunk)
                return height<=space
            if len(imgs)==1 and not paragraphs and all(fit_notes([e]) for e in entries):
                chunks = list(batches(entries,4,fit_notes))
                for i in range(len(chunks)-1,0,-1):
                    before,after=chunks[i-1],chunks[i]
                    while len(before)>len(after)+1 and fit_notes([before[-1],*after]):
                        after.insert(0,before.pop())
                for chunk in chunks:
                    page=dict(r,图片=imgs,要点=chunk)
                    if start>1:page['起始要点']=start
                    yield page
                    start+=len(chunk)
            else:
                yield from pages_for({k:v for k,v in r.items() if k not in ('要点','起始要点','图文间距')})
                notes={k:v for k,v in r.items() if k in COMMON and k!='说明'}
                if notes.get('标题字形') == '猴尊宋体':
                    notes.pop('标题字形')
                yield from pages_for(list_page(dict(notes,起始序号=start),entries))
            return
        beside=len(imgs)==1 and side_height<=space
        for chunk in batches(imgs,6):
            page=dict(r,图片=chunk)
            page.pop('正文',None)
            if beside and paragraphs:
                page['正文']=paragraphs
            yield page
        if paragraphs and not beside:
            detail={k:v for k,v in r.items() if k in COMMON and k!='说明'}
            if detail.get('标题字形') == '猴尊宋体':
                detail.pop('标题字形')
            yield from pages_for(list_page(detail,[{'说明':p} for p in paragraphs]))
    elif layout=='data-table':
        yield from data.table_parts(r)
    elif layout=='data-chart':
        labels,series=data.series_values(r)
        units=[words(s.get('单位',r.get('单位')),'系列单位',required=False) for s in r['系列']]
        mixed=len(set(units))>1
        if not mixed and units[0]:
            r['单位']=units[0]
        if '数值标签' in r and type(r['数值标签']) is not bool:
            raise ValueError('数值标签填写 true 或 false')
        if not r.get('图形') and r.get('关系') in chart_variants.LIMITS:
            r['图形'] = r['关系']
        if r.get('图形') in chart_variants.LIMITS:
            chart_variants.validate(r, labels, series, units)
            yield r
            return
        if not r.get('图形'):r['图形']='折线' if r.get('关系')=='趋势' or temporal(labels) else '柱图'
        data.chart_kind(r)
        # Keep full values and a single scale; a dense matrix reads better as a table.
        if (mixed or r.get('关系')=='查值' or len(series)>4 or len(labels)>14 or max(map(text_units,labels))*31>(1460/len(labels))-12
                or sum(text_units(name)*30+85 for name,_ in series)>1450):
            table={k:v for k,v in r.items() if k in COMMON or k=='单位'}
            names=[name for name,_ in series]
            if mixed:
                table.pop('单位',None)
                names=[f'{name}（{unit}）' if unit else name for name,unit in zip(names,units)]
            table.update(版式='data-table',表头=['类别']+names,
                         行=[[label]+[s['数值'][i] for s in r['系列']] for i,label in enumerate(labels)])
            yield from data.table_parts(table)
        else:yield r
    elif layout=='deliverable-list':
        seq=adaptive.items(r.get('成果'))
        focus=r.get('重点步骤')
        if focus is not None and (type(focus) is not int or not 1<=focus<=len(seq)):
            raise ValueError('重点步骤超出实际步骤数')
        offset=r.get('起始序号',1)
        if type(offset) is not int or offset<1:raise ValueError('起始序号填写正整数')
        entries = [(index,part) for index,item in enumerate(seq,1) for part in fit_item(item)]
        fits = lambda batch: list_fits([part for _,part in batch])
        chunks = list(batches(entries,5,fits))
        for i in range(len(chunks)-1,0,-1):
            before,after = chunks[i-1],chunks[i]
            while len(before)>len(after)+1 and fits([before[-1],*after]):
                after.insert(0,before.pop())
        for i,chunk in enumerate(chunks):
            # A continuation still belongs to the same original step.
            start = chunk[0][0] - 1
            page=dict(r,成果=[part for _,part in chunk])
            if start or '起始序号' in r:page['起始序号']=offset+start
            page.pop('重点步骤',None)
            for local,(index,_) in enumerate(chunk,1):
                if index==focus:
                    page['重点步骤']=local
                    break
            if i<len(chunks)-1:page.pop('页尾',None)
            yield page
    else:yield r


def prepare(brief):
    if not isinstance(brief,dict):
        raise ValueError('提纲需要演示名称和页面')
    if '页面' in brief and '提纲' in brief and brief['页面'] != brief['提纲']:
        raise ValueError('「页面」和「提纲」内容不同，请只保留要出稿的一份')
    rows=brief.get('页面',brief.get('提纲'))
    if not isinstance(rows,list) or not rows:raise ValueError('请提供非空的页面或提纲')
    working=deepcopy(rows);ids=[]
    for i,r in enumerate(working,1):
        if not isinstance(r,dict):raise ValueError(f'提纲第 {i} 页需要标题及对应材料')
        if isinstance(r.get('版式'), str) and not r['版式'].strip():
            r.pop('版式')
        ident=r.setdefault('标识',f'page-{i:02d}')
        if not isinstance(ident,str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,63}',ident) or ident in ids:
            raise ValueError(f'第 {i} 页标识重复或格式有误')
        ids.append(ident)
    reserved=set(ids);pages=[];last={}
    for page_number,r in enumerate(working,1):
        try:
            for key in sorted(ART_FIELDS & r.keys()):
                if words(r[key], key, required=False):
                    r[key] = short_script(r[key], key, dotted=key=='英文副题')
                else:
                    del r[key]
            parts=[part for material in material_blocks(r) for part in pages_for(choose(material))]
            for key in sorted(ART_FIELDS & r.keys()):
                if not any(key in part for part in parts):
                    raise ValueError(f'当前内容无法保留「{key}」的艺术字位置，请调整选版或另排')
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            raise ValueError(f'第 {page_number} 页「{r.get("标题",r["标识"])}」：{e}') from e
        for i,page in enumerate(parts,1):
            # This includes charts that need a table to preserve mixed units or dense labels.
            if page['版式'] == 'data-table' and r.get('版式') in (None, '自动') and not r.get('沿用版式'):
                page.setdefault('表头配色', '暖金')
            if i>1:
                serial=i
                while True:
                    suffix=f'-p{serial}';ident=r['标识'][:64-len(suffix)]+suffix
                    if ident not in reserved:break
                    serial+=1
                reserved.add(ident);page['标识']=ident
            pages.append(page)
        last[r['标识']]=parts[-1]['标识']
    for page in pages:
        for card in page.get('目录',[]):
            start=card.get('起页')
            start_id=ids[start-1] if type(start) is int and 1<=start<=len(ids) else start
            if '止页' not in card and last.get(start_id,start_id)!=start_id:
                card['止页']=start_id
            for key in ['起页','止页']:
                if key not in card:continue
                ref=card[key]
                if type(ref) is int and 1<=ref<=len(ids):ref=ids[ref-1]
                card[key]=last.get(ref,ref) if key=='止页' else ref
    result=dict(brief,页面=pages);result.pop('提纲',None)
    return result


def read(path):
    path=Path(path)
    if path.suffix.lower()=='.json':
        brief=json.loads(path.read_text(encoding='utf-8-sig'))
        if isinstance(brief,dict):
            brief.setdefault('背景','paper')
        return brief
    return markdown(path.read_text(encoding='utf-8-sig'),path.stem)


def markdown(source,fallback_title):
    name=fallback_title;title='';rows=[];blocks=[];mode=None;chunk=[]
    named=False
    def ordered(values):
        numbers, labels = zip(*values)
        start = numbers[0]
        # Repeated "1." is Markdown's automatic numbering convention.
        if set(numbers) != {1} and (start < 1 or any(n != start+i for i,n in enumerate(numbers))):
            raise ValueError(f'「{title or name}」步骤编号须从正整数连续排列，分段请加标题')
        return start, list(labels)
    def close_block():
        nonlocal mode,chunk
        if chunk and mode=='引用行':
            source=re.fullmatch(r'(?:出处[：:]\s*|来源[：:]\s*|—+\s*|--\s+)(.+)',chunk[-1])
            entry={'原话':'\n'.join(chunk[:-1] if source and len(chunk)>1 else chunk)}
            if source and len(chunk)>1:entry['出处']=source[1]
            if blocks and blocks[-1][0]=='引语':blocks[-1][1].append(entry)
            else:blocks.append(('引语',[entry]))
        elif chunk:blocks.append((mode,chunk))
        mode=None;chunk=[]
    def close_page():
        close_block()
        if len(blocks)==2 and {k for k,_ in blocks}=={'图片','正文'}:
            rows.append({'标题':title or name,**dict(blocks)})
            blocks.clear()
            return
        lead=''
        if len(blocks)>1 and blocks[0][0]=='正文' and len(' '.join(blocks[0][1]))<=100:
            lead='\n'.join(blocks.pop(0)[1])
        if len(blocks)==2:
            materials = dict(blocks)
            notes = materials.get('条目') or materials.get('步骤')
            if notes and len(materials.get('图片',[]))==1:
                start = 1
                if '步骤' in materials:
                    start, notes = ordered(notes)
                page = {'标题':title or name, '图片':materials['图片'], '要点':notes}
                if start != 1:
                    page['起始要点'] = start
                if lead:
                    page['说明'] = lead
                rows.append(page)
                blocks.clear()
                return
        if not blocks and title:rows.append({'标题':title})
        for k,values in blocks:
            row={'标题':title or name}
            if lead:row['说明']=lead;lead=''
            if k=='表格':
                raw=[[c.strip() for c in re.split(r'(?<!\\)\|',line.strip().strip('|'))] for line in values]
                if len(raw)<3 or not all(re.fullmatch(r':?-{3,}:?',c) for c in raw[1]):
                    raise ValueError('Markdown 表格需要表头、分隔行与数据行')
                row.update(表头=[v.replace(r'\|','|') for v in raw[0]],行=[[v.replace(r'\|','|') for v in r] for r in raw[2:]])
            elif k=='步骤':
                start, row[k] = ordered(values)
                if start != 1:
                    row['起始序号'] = start
            else:row[k]=values
            rows.append(row)
        blocks.clear()
    for raw in source.splitlines():
        line=raw.strip()
        if not line:
            if mode in ('正文','引用行'):close_block()
            continue
        heading=re.fullmatch(r'(#{1,6})\s+(.+)',line)
        if heading:
            close_page()
            if len(heading[1])==1 and not named and not rows and not title:
                name=heading[2]
                named=True
            else:title=heading[2]
            continue
        image=re.fullmatch(r'!\[([^\]]*)\]\((.+)\)',line)
        bullet=re.match(r'^(?:[-*+]\s+|(\d+)(?:[.)]\s+|[、）]\s*))(.+)',line)
        if line.startswith('>'):k,v='引用行',line[1:].lstrip()
        elif image:k,v='图片',{'文件':image[2].strip('<>'),'图注':image[1]}
        elif bullet and bullet[1]:k,v='步骤',(int(bullet[1]),bullet[2])
        elif bullet:k,v='条目',bullet[2]
        elif line.startswith('|'):k,v='表格',line
        else:k,v='正文',line
        if k!=mode:close_block();mode=k
        chunk.append(v)
    close_page()
    if not rows:rows=[{'标题':name}]
    return {'演示名称':name,'背景':'paper','页面':rows}
