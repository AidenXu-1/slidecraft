"""Content-driven layouts for lists, media and quantitative evidence."""
from html import escape
from math import ceil
import re
from pathlib import Path

from course_pages import IMAGES, VIDEOS, balance_attr, local_asset, short_script, step, words, wrap_page, text_units, line_count as lines
import data_layouts
import chart_variants
import editorial_pages
import point_summary
import relationship_diagram

def table_rule(color):
    return f'标题、表头、单位与所有单元格居中。{color}表头，白与雾银交替铺行，重点列可用暗红强调。续页重复表头，宽表保留首列。'


LAYOUTS = {
    point_summary.LAYOUT_ID: point_summary.LAYOUT,
    relationship_diagram.LAYOUT_ID: (relationship_diagram.NAME, relationship_diagram.USE_WHEN),
    'chapter-tabs': ('横签目录', '快速浏览章节，可直接跳到对应页'),
    'phase-roadmap': ('阶段路线', '用短标题讲清有先后顺序的几个阶段'),
    'quote-pair': ('引语对读', '并排听两个人的原话，或对读两段摘录，出处紧随各段'),
    'ratio-indicators': ('独立比例读数', '逐项看完成率或覆盖率，每项都以各自的总量为 100%'),
    'screen-gallery': ('三部手机教学', '用三个等大的手机框并排展示视频案例、构图照片或界面截图'),
    'media-panel': ('自由图文', '把一张图放大、两张等权对照，或把多张图排成等大图组'),
    'data-table': ('通用比较表', '自定表头、单位和行列，用原值比较或查阅'),
    'data-chart': ('数值图表', '柱图、折线、前后对照、百格占比、分组走势和构成对比'),
}
RULES = {
    point_summary.LAYOUT_ID: point_summary.RULE,
    relationship_diagram.LAYOUT_ID: relationship_diagram.RULE,
    'chapter-tabs': '暖金底签承托章名，纸白编号牌叠在右前方并下错一层。四章排两行，末行居中。填入起页时，整张横签可点击。',
    'phase-roadmap': '沿轻微抬升的虚线依次读阶段，节点说明跟在标题下。每页最多四段，长说明改用编号清单。',
    'quote-pair': '两段短引语用等大的浅纸面并排，正文共用起读线，出处齐底。可在标题下放英文手写副题。长引语单栏续页。',
    'ratio-indicators': '一至四个等大细圆环各代表 100%，数字置于环内，口径贴近指标名。明确指定时只强调一个指标。',
    'screen-gallery': '三部石墨色手机等大并列，屏内按原比例显示素材。每个短片都能独立点播，播放下一条或翻页时暂停上一条。',
    'media-panel': '图旁标题贴近正文。双图向两侧适度展开，图注可使用图片两边的留白。图组按原比例和实际画幅控制大小。',
    'data-table': table_rule('暖金'),
    'data-chart': '柱图共用零线，多条折线用不同线型。前后对照可点选差值，百格占比可切换分组，分组走势同步选期，构成对比逐项突出占比。',
}
EXAMPLES = {
    point_summary.LAYOUT_ID: point_summary.EXAMPLE,
    relationship_diagram.LAYOUT_ID: relationship_diagram.EXAMPLE,
    'chapter-tabs': {'标题':'目录','目录':['章节标题一','章节标题二','章节标题三','章节标题四']},
    'phase-roadmap': {'标题':'阶段路线主题','阶段':[
        {'标题':f'阶段{i}', '说明':f'第{i}阶段的主要任务'} for i in '一二三四']},
    'quote-pair': {'标题':'两段引语的共同话题','英文副题':'Two Perspectives','引语':[
        {'原话':'摘录第一段原话，保留说话人的表达。','出处':'引语来源一'},
        {'原话':'摘录回应同一问题的第二段原话。','出处':'引语来源二'}]},
    'ratio-indicators': {'标题':'完成比例对照','比例指标':[
        {'名称':'指标一','百分比':'75%','口径':'完成 9 项 / 共 12 项'},
        {'名称':'指标二','百分比':'50%','口径':'完成 8 项 / 共 16 项'}],'重点指标':'指标一'},
    'screen-gallery': {'标题':'手机画面展示主题','手机素材':[
        {'文件':'素材/竖屏片段.mp4','封面':'素材/竖屏封面.jpg','图注':'视频观察点'},
        {'文件':'素材/竖屏图片.jpg','图注':'图片观察点'},
        {'文件':'素材/界面截图.png','图注':'界面观察点'}]},
    'media-panel': {'标题':'双图对照主题','图片':[{'文件':'素材/左图.jpg','图注':'左图观察点'},
                                         {'文件':'素材/右图.jpg','图注':'右图观察点'}]},
    'data-table': {'标题':'对比指标与范围','表头配色':'暖金','表头':['比较对象','指标一（秒）','指标二（次）'],
                   '行':[['对象 A',18.5,12],['对象 B',16,15]],'重点列':'指标一（秒）'},
    'data-chart': {'标题':'指标变化趋势','图形':'折线','单位':'秒','类别':['第 1 期','第 2 期','第 3 期','第 4 期'],
                   '系列':[{'名称':'指标名称','数值':[12,17.5,10,15]}]},
}
MOTION = ('标题先出现，内容按组进入', '标题与内容组淡出')
PRESETS = {'three-reasons':'居中','four-questions':'左齐',
           'homepage-check':'居中'}


def head(row, *, directory=False, script='', title_note=''):
    title = words(row.get('标题'), '标题', required=False)
    lead = words(row.get('说明'), '说明', required=False)
    parts = f'<h1 data-measure>{escape(title)}</h1>' if title else ''
    extra_class = ''
    if directory and title == '目录':
        extra_class = ' directory-bilingual'
        parts = (
            '<span class="directory-heading-echo" aria-hidden="true">CONTENTS</span>'
            f'<h1 data-measure>{escape(title)} <span class="directory-heading-en" lang="en">CONTENTS</span></h1>'
        )
    if title_note:
        parts = (f'<div class="media-title-lockup">{parts}'
                 f'<p class="media-script-note" lang="en" data-measure>{escape(title_note)}</p></div>')
    if script:
        parts += f'<p class="adaptive-script-lead" lang="en" data-measure>{escape(script)}</p>'
    elif lead:
        parts += f'<p data-measure>{escape(lead)}</p>'
    return f'<header class="adaptive-head{extra_class}">{parts}</header>' if parts else ''


def items(values):
    if not isinstance(values, list) or not values:
        raise ValueError('条目至少需要一项')
    result = []
    for i, value in enumerate(values, 1):
        if isinstance(value, str):
            value = {'标题': value}
        if not isinstance(value, dict) or set(value) - {'标题','说明','例子'}:
            raise ValueError(f'第 {i} 项可填写标题、说明和例子')
        item = {'标题':words(value.get('标题'), f'第 {i} 项标题', required=False)}
        for key in ('说明','例子'):
            if key in value:
                item[key] = words(value[key], key, required=False)
        if not any(item.values()):
            raise ValueError(f'第 {i} 项需要文字')
        result.append(item)
    return result


def reading_layout(group, row):
    # A row of display words should still read at a glance at projection size.
    return (lines(row.get('标题', ''), 17) > 1 or lines(row.get('说明', ''), 30) > 1
            or any(lines(item['标题'], 9) > 1 or text_units(item.get('说明', '')) > 18
                   or text_units(item.get('例子', '')) > 16
                   or any(item.get(k,'').count('\n') > 1 for k in ('说明','例子')) for item in group))


def phone_gallery(row, base, files):
    entries = row.get('手机素材')
    if not isinstance(entries,list) or len(entries) != 3:
        raise ValueError('三部手机教学需要三个素材，每格可放一张图或一段视频')
    figures = []
    for index,value in enumerate(entries):
        label = f'第 {index+1} 部手机'
        value = {'文件':value} if isinstance(value,str) else dict(value)
        if set(value) - {'文件','图注','说明','适配','取景','封面'}:
            raise ValueError(f'{label}可填写文件、图注、说明、适配、取景和视频封面')
        asset = local_asset(value.get('文件'),base,files,IMAGES | VIDEOS,label)
        value['文件'] = asset
        caption = words(value.get('图注'),'图注',required=False)
        description = escape(words(value.get('说明') or caption or label, '素材说明'))
        fit = value.get('适配','contain')
        position = words(value.get('取景','50% 50%'), '取景')
        if fit not in ('contain','cover') or not re.fullmatch(r'center|(?:100|[0-9]{1,2})% (?:100|[0-9]{1,2})%',position):
            raise ValueError(f'{label}适配可选 contain 或 cover，取景可填百分比')
        style = f'object-fit:{fit};object-position:{position}'
        if Path(asset).suffix in VIDEOS:
            poster = ''
            if value.get('封面'):
                value['封面'] = local_asset(value['封面'],base,files,IMAGES,label+'封面')
                poster = f' poster="{escape(value["封面"])}"'
            player = (f'<video src="{escape(asset)}"{poster} controls playsinline preload="metadata" '
                      f'aria-label="{description}" style="{style}"></video>')
        else:
            if '封面' in value:
                raise ValueError(f'{label}只有视频需要单独填写封面')
            player = f'<img src="{escape(asset)}" alt="{description}" style="{style}">'
        entries[index] = value
        figcap = f'<figcaption data-measure>{escape(caption)}</figcaption>' if caption else ''
        figures.append('<figure class="phone-example"><div class="phone-frame"><div class="phone-screen">'
                       + player + '</div></div>' + figcap + '</figure>')
    return ('<div class="adaptive-page phone-lesson">' + head(row) +
            '<div class="adaptive-main phones-row">'+''.join(figures)+'</div></div>')


def media(row, base, files):
    images = row.get('图片')
    if not isinstance(images,list) or not 1 <= len(images) <= 6:
        raise ValueError('自由图文每页接受一至六张图片')
    n = len(images)
    cols = n if n<=3 else ceil(n/2)
    figures = []
    for i, value in enumerate(images):
        value = {'文件':value} if isinstance(value,str) else value
        if not isinstance(value,dict) or set(value)-{'文件','图注','说明','适配','取景'}:
            raise ValueError('每张图片需要文件，可附图注、说明与适配')
        asset = local_asset(value.get('文件'),base,files,IMAGES,f'第 {i+1} 张图片')
        caption = words(value.get('图注'),'图注',required=False)
        alt = words(value.get('说明') or caption or row.get('标题'),'图片说明',required=False)
        fit = value.get('适配','contain')
        if fit not in ('contain','cover'):
            raise ValueError('图片适配填写 contain 或 cover')
        position=words(value.get('取景','50% 50%'),'取景')
        if not re.fullmatch(r'center|(?:100|[0-9]{1,2})% (?:100|[0-9]{1,2})%',position):
            raise ValueError('取景可填写百分比，例如 50% 35%')
        images[i] = dict(value,文件=asset)
        figcap = f'<figcaption data-measure>{escape(caption)}</figcaption>' if caption else ''
        figures.append(f'<figure><div class="media-window"><img src="{escape(asset)}" alt="{escape(alt)}" '
                       f'style="object-fit:{fit};object-position:{position}"></div>{figcap}</figure>')
    paragraphs = row.get('正文', [])
    script_note = row.get('图文题记')
    with_copy = bool(paragraphs or row.get('要点') or script_note)
    grid_style = f'--columns:{cols}'
    if n == 2 and not with_copy and (row.get('标题') or row.get('说明')):
        grid_style += ';position:relative;inset-block-start:24px'
    pair = ' media-pair' if n == 2 else ''
    grid = f'<div class="adaptive-main media-grid{pair}" style="{grid_style}">' + ''.join(figures) + '</div>'
    if with_copy:
        side = row.get('图位','左')
        if side not in ('左','右'):
            raise ValueError('图位填写左或右')
        if row.get('要点'):
            start=row.get('起始要点',1)
            notes=[]
            note_width = 18 if row.get('图文间距') == '宽' else 19
            for index,item in enumerate(row['要点'],start):
                name=f'<strong>{escape(item["标题"])}</strong>' if item.get('标题') else ''
                detail=''.join(f'<p{balance_attr(item[k], note_width)}>{escape(item[k])}</p>'
                               for k in ('说明','例子') if item.get(k))
                notes.append(f'<li><span class="note-index" aria-hidden="true">{index:02d}</span><div>{name}{detail}</div></li>')
            spacing = ' data-copy-spacing="wide"' if row.get('图文间距') == '宽' else ''
            return (f'<div class="adaptive-page media-content media-with-copy media-with-notes" data-image-side="{side}"{spacing}>'
                    f'<div class="media-text">{head(row)}<ol class="adaptive-main photo-notes" start="{start}">'
                    +''.join(notes)+'</ol></div>'+grid+'</div>')
        short = (len(paragraphs) == 1 and not script_note and not row.get('说明') and
                 not row.get('标题字形') and not row.get('手写尾题') and
                 lines(row.get('标题', ''), 9) <= 1 and lines(paragraphs[0], 12) <= 2)
        variant = ' media-with-title-note' if script_note else ' media-short-copy' if short else ''
        wrap = ' data-balance="12"' if short and text_units(paragraphs[0]) > 12 else ''
        copy = ''.join(f'<p data-measure{wrap}>{escape(p)}</p>' for p in paragraphs)
        return (f'<div class="adaptive-page media-content media-with-copy{variant}" data-image-side="{side}">'
                f'<div class="media-text">{head(row, title_note=script_note or "")}'
                f'<div class="adaptive-main media-copy">{copy}</div></div>{grid}</div>')
    return f'<div class="adaptive-page media-content media-gallery">{head(row)}{grid}</div>'


def render(layout,row,number,base,files,page_ids):
    script = ''
    if layout == 'quote-pair':
        if words(row.get('说明'), '说明', required=False):
            raise ValueError('引语对读的题签用「英文副题」，出处与说明可随各条原话填写')
        script = words(row.get('英文副题'), '英文副题', required=False)
    content = {'quoteSubtitle':script} if script else {}
    heading = head(row,directory=layout=='chapter-tabs',script=script)
    if layout == 'chapter-tabs':
        main = editorial_pages.directory_body(row,page_ids,number)
        body = f'<div class="adaptive-page directory-page">{heading}{main}</div>'
    elif layout == 'phase-roadmap':
        main = editorial_pages.phase_body(row)
        body = f'<div class="adaptive-page roadmap-page">{heading}{main}</div>'
    elif layout == 'screen-gallery':
        body = phone_gallery(row,base,files)
    elif layout == 'media-panel':
        body = media(row,base,files)
    elif layout == point_summary.LAYOUT_ID:
        body = point_summary.body(row)
    elif layout == relationship_diagram.LAYOUT_ID:
        body = relationship_diagram.body(row,heading)
    elif layout in ('quote-pair','ratio-indicators'):
        main=editorial_pages.quote_body(row) if layout=='quote-pair' else editorial_pages.ratio_body(row)
        paired = row.get('图文样式') == '引语对读' and len(row['引语']) == 2
        composition = ' data-composition="quotes"' if paired else ''
        body=f'<div class="adaptive-page editorial-page"{composition}>{heading}{main}</div>'
    elif layout == 'data-chart' and row.get('图形') in chart_variants.LIMITS:
        content['chart'] = chart_variants.payload(row)
        kind = content['chart']['kind']
        body = (f'<div class="adaptive-page interactive-canvas" data-kind="{kind}">{heading}'
                f'<div class="adaptive-main chart-interactive" data-kind="{kind}"></div></div>')
    else:
        main = data_layouts.table(row) if layout=='data-table' else data_layouts.chart(row)
        variant = ' table-page' if layout == 'data-table' else ''
        body = f'<div class="adaptive-page quantitative-page{variant}">{heading}{main}</div>'
    groups = [step('.adaptive-head','标题与说明',kind='up',duration=400,exit_kind='fade')] if heading else []
    groups.append(step('.adaptive-main','主体内容',delay=90 if groups else 0,exit_kind='fade'))
    title = words(row.get('标题'),'标题',required=False)
    return wrap_page(layout,title,row['标识'],number,body,content,groups,MOTION)


def inspect(layout):
    name,use = LAYOUTS[layout]
    result={'名称':name,'适用':use,'布局':RULES[layout],'入场':MOTION[0],'离场':MOTION[1],
            '清单示例':{'版式':layout,'标识':layout,**EXAMPLES[layout]}}
    if layout=='data-chart':
        result.update(chart_variants.examples())
    if layout==relationship_diagram.LAYOUT_ID:
        result['条件分支'] = {'标题':'分支判断主题', '关系':'分支',
            '节点':[{'标识':'start','标题':'起始问题'},
                    {'标识':'a','说明':'判断条件一','标题':'对应动作一'},
                    {'标识':'b','说明':'判断条件二','标题':'对应动作二'}],
            '连线':[{'从':'start','到':'a'}, {'从':'start','到':'b'}]}
    if layout=='media-panel':
        result['单图与编号要点']={'标题':'主图讲解主题','图片':['素材/主图.jpg'],
                              '要点':[{'标题':'观察点一','说明':'说明先看画面哪里。'},{'标题':'观察点二','说明':'指出值得关注的细节。'}],
                              '图文间距':'宽'}
        result['单图与手写题记']={'标题':'概念名称','标题字形':'猴尊宋体',
                              '图片':['素材/概念配图.jpg'],'图位':'右','正文':['用一句话解释概念。','再给一个贴切的例子。'],
                              '图文题记':'Key Concept'}
    return result
