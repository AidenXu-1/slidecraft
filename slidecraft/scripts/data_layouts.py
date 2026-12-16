"""Editable values in the brief, measured axes in the portable slide."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from html import escape
import math
import re

from course_pages import balance_attr, words, text_units, line_count

COLORS = ('#a3313c', '#303339', '#5e646d', '#80868e')
DASHES = ('','14 6','3 6','14 5 3 5')
TABLE_WIDTH = 1560


def cell(value):
    if value is None:
        return ''
    if type(value) not in (str,int,float) or (type(value) is float and not math.isfinite(value)):
        raise ValueError('表格单元格填写文字、有限数字或空值')
    return str(value)


def table_values(row):
    headers, rows = row.get('表头'),row.get('行')
    if not isinstance(headers,list) or not headers or not isinstance(rows,list) or not rows:
        raise ValueError('比较表需要表头和至少一行数据')
    headers = [words(v,'列名') for v in headers]
    for n,r in enumerate(rows,1):
        if not isinstance(r,list) or len(r)!=len(headers):
            raise ValueError(f'表格第 {n} 行有别于表头的 {len(headers)} 列，请核对')
        for v in r:
            cell(v)
    return headers,rows


ANSWERS = {'是':'yes', '支持':'yes', 'yes':'yes', '否':'no', '不支持':'no', 'no':'no'}


def column_specs(headers, rows, saved=None):
    if saved is not None and (not isinstance(saved,list) or len(saved)!=len(headers)):
        raise ValueError('表格的列排版应与表头一一对应')
    result=[]
    for index,header in enumerate(headers):
        values=[cell(row[index]) for row in rows]
        present={v.strip().lower() for v in values if v.strip()}
        if present and all(re.fullmatch(r'[+-]?\d+(?:[.,]\d+)*(?:%)?',v) for v in present):
            kind='数值'
        elif present and present<=ANSWERS.keys():
            kind='状态'
        else:
            kind='文字'
        weight=min(30,max(5,text_units(header),*(text_units(v) for v in values)))
        if saved is not None:
            spec=saved[index]
            if (not isinstance(spec,dict) or set(spec)!={'宽度权重','类型'} or
                type(spec['宽度权重']) not in (int,float) or not 1<=spec['宽度权重']<=30 or
                spec['类型'] not in ('数值','状态','文字')):
                raise ValueError('列排版需要有效的宽度权重和类型')
            weight=spec['宽度权重']
            if not present or spec['类型']=='文字':
                kind=spec['类型']
        result.append({'宽度权重':weight,'类型':kind})
    return result


def column_widths(specs):
    total=sum(s['宽度权重'] for s in specs)
    return [TABLE_WIDTH*(.35/len(specs)+.65*s['宽度权重']/total) for s in specs]


def table_fits(row, headers, records, specs, roomy=False):
    widths=column_widths(specs)
    def height(values,header=False):
        counts=[]
        for v,w,spec in zip(values,widths,specs):
            size=30 if header else (43 if roomy and spec['类型']=='数值' else 37 if roomy else 34)
            lines=max(1,line_count(cell(v),max(1,(w-58)/size)))
            counts.append(lines*size*(1.28 if header else 1.38))
        return (44 if header else 50 if roomy else 32)+max(counts)
    capacity=866-line_count(row.get('标题',''),19)*101-line_count(row.get('说明',''),48)*50
    if row.get('单位'):
        capacity-=54
    return height(headers,True)+sum(height(values) for values in records)<=capacity


def table_parts(row):
    headers, rows = table_values(row)
    focus = row.get('重点列')
    if focus is not None and (not isinstance(focus,str) or headers.count(focus)!=1):
        raise ValueError('重点列需要与一个完整列名匹配，包括单位')
    specs=column_specs(headers,rows,row.get('列排版'))
    # Across wide tables, keep the first column as a common key.
    groups = max(1,math.ceil((len(headers)-1)/5))
    count,extra = divmod(len(headers)-1,groups)
    col_groups=[]
    start=1
    for i in range(groups):
        stop=start+count+(i<extra)
        col_groups.append([0,*range(start,stop)])
        start=stop
    for indices in col_groups:
        hs = [headers[i] for i in indices]
        rs = [[r[i] for i in indices] for r in rows]
        group_specs = [specs[i] for i in indices]
        def fits(batch):
            return table_fits(row,hs,batch,group_specs)
        chunks,chunk = [],[]
        for record in rs:
            if chunk and not fits(chunk+[record]):
                chunks.append(chunk)
                chunk=[]
            if not chunk and not fits([record]):
                raise ValueError('表格中有单行文字超出一页，请将这行分段并保留原值')
            chunk.append(record)
        if chunk:
            chunks.append(chunk)
        for i in range(len(chunks)-1,0,-1):
            before,after=chunks[i-1],chunks[i]
            while len(before)>len(after)+1 and fits([before[-1],*after]):
                after.insert(0,before.pop())
        for chunk in chunks:
            page = dict(row,表头=hs,行=chunk)
            if len(chunks)>1 or '列排版' in row:
                page['列排版']=group_specs
            if focus not in hs:page.pop('重点列',None)
            yield page


def table(row):
    hs,rs=table_values(row)
    header_color = row.get('表头配色')
    if header_color not in (None, '暖金'):
        raise ValueError('表头配色可填写「暖金」')
    color_attr = ' data-header-color="gold"' if header_color == '暖金' else ''
    specs=column_specs(hs,rs,row.get('列排版'))
    widths=column_widths(specs)
    cols=''.join(f'<col style="width:{w/TABLE_WIDTH*100:.3f}%">' for w in widths)
    density = 'open' if len(rs)<=4 and table_fits(row,hs,rs,specs,roomy=True) else 'compact'
    size = 37 if density == 'open' else 34
    def tr(values,header=False):
        cells=[]
        for i,v in enumerate(values):
            tag='th' if header or i==0 else 'td'
            attrs=' scope="col"' if header else (' scope="row"' if i==0 else '')
            classes = [cls for cls,enabled in [('number',specs[i]['类型']=='数值'),('status',specs[i]['类型']=='状态'),
                                                ('column-focus',hs[i]==row.get('重点列'))] if enabled]
            if classes:attrs+=' class="'+' '.join(classes)+'"'
            if not header and specs[i]['类型'] == '文字':
                attrs += balance_attr(cell(v), (widths[i]-58)/size)
            value = escape(cell(v))
            unit = re.fullmatch(r'(.+?)([（(][^()（）\n]{1,16}[)）])', cell(v)) if header else None
            if unit:
                value = f'{escape(unit[1])}<span class="table-unit">{escape(unit[2])}</span>'
            if not header and specs[i]['类型']=='状态' and cell(v).strip():
                answer = ANSWERS[cell(v).strip().lower()]
                value = f'<span class="table-answer" data-answer="{answer}">{value}</span>'
            cells.append(f'<{tag}{attrs}>{value}</{tag}>')
        return '<tr>'+''.join(cells)+'</tr>'
    caption = words(row.get('单位'),'单位',required=False)
    cap = f'<caption>单位　{escape(caption)}</caption>' if caption else ''
    return (f'<div class="adaptive-main value-table" data-density="{density}"{color_attr}><table>{cap}<colgroup>{cols}</colgroup><thead>{tr(hs,True)}</thead>'
            +'<tbody>'+''.join(tr(r) for r in rs)+'</tbody></table></div>')


def series_values(row):
    labels, data = row.get('类别'),row.get('系列')
    if not isinstance(labels,list) or not labels or not isinstance(data,list) or not data:
        raise ValueError('图表需要类别及至少一组数列')
    labels = [words(v,'类别名称') for v in labels]
    result=[]
    for s in data:
        if not isinstance(s,dict) or set(s)-{'名称','数值','单位'}:
            raise ValueError('每个系列填写名称、数值，可另附单位')
        name=words(s.get('名称'),'系列名')
        values=s.get('数值')
        if not isinstance(values,list) or len(values)!=len(labels):
            raise ValueError(f'「{name}」的数值个数须与类别数相同')
        if any(type(v) not in (int,float) or (type(v) is float and not math.isfinite(v)) for v in values):
            raise ValueError(f'「{name}」包含非数值或空值；保留空值可改用比较表')
        result.append((name,[Decimal(str(v)) for v in values]))
    return labels,result


def chart_kind(row):
    kind=row.get('图形','柱图')
    if kind in ('折线','折线图','line'):return 'line'
    if kind in ('柱图','柱状图','柱状','bar'):return 'bar'
    raise ValueError('图形填写柱图或折线')


def formatted(number):
    if number==0:return '0'
    if number.adjusted()>8 or number.adjusted()<-4:
        return format(number.normalize(),'E')
    s=format(number,'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s


def axis(values):
    low,high=min(min(values),Decimal(0)),max(max(values),Decimal(0))
    if low==high: high=Decimal(1)
    step=(high-low)/4
    power=Decimal(10)**step.adjusted()
    step=next(x*power for x in map(Decimal,('1','2','2.5','5','10')) if x*power>=step)
    lo=(low/step).to_integral_value(rounding=ROUND_FLOOR)*step
    hi=(high/step).to_integral_value(rounding=ROUND_CEILING)*step
    return lo,hi,[lo+step*n for n in range(int((hi-lo)/step)+1)]


def chart(row):
    labels,series=series_values(row);kind=chart_kind(row)
    unit=words(row.get('单位'),'单位',required=False)
    values=[v for _,seq in series for v in seq]
    lo,hi,ticks=axis(values)
    left=max(128,min(276,32+max(len(formatted(t)) for t in ticks)*18))
    right,top,bottom=1620,38,494
    def y(v):return bottom-float((v-lo)/(hi-lo))*(bottom-top)
    slot=(right-left)/len(labels)
    def x(i):return left+(i+.5)*slot
    # Keep the full legend and original scale for dense or multi-series comparisons.
    trend = (kind == 'line' and len(series) == 1 and len(labels) <= 8
             and max(len(formatted(v)) for v in values) * 42 <= slot)
    show_values = row.get('数值标签', len(series) == 1 and len(labels) <= 8)
    # A negative value is printed below its point. Reserve space above the categories.
    if trend and show_values and min(values) < 0 and y(min(values)) > 460:
        bottom = 460
    radius = 11 if trend else 7
    pieces=[]
    for tick in ticks:
        pos=y(tick); cls='zero' if tick==0 else 'guide'
        pieces.append(f'<line class="{cls}" x1="{left}" x2="{right}" y1="{pos:.2f}" y2="{pos:.2f}"/>'
                      f'<text class="axis-label" x="{left-18}" y="{pos:.2f}" text-anchor="end" dominant-baseline="middle">{formatted(tick)}</text>')
    for i,label in enumerate(labels):
        pieces.append(f'<text class="category" x="{x(i):.2f}" y="586" text-anchor="middle">{escape(label)}</text>')
    legend=[]
    for j,(name,seq) in enumerate(series):
        color=COLORS[j];dash=DASHES[j]
        if kind=='line' and dash:
            pattern=('dashed','dotted','dashed')[j-1]
            sample=f'height:0;width:40px;border-top:5px {pattern} {color}'
        else:
            sample=f'background:{color}'
        legend.append(f'<li><i style="{sample}"></i>{escape(name)}</li>')
        if kind=='line':
            points=' '.join(f'{x(i):.2f},{y(v):.2f}' for i,v in enumerate(seq))
            pieces.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="5" stroke-dasharray="{dash}"/>')
        bw=slot*.65/len(series)
        for i,v in enumerate(seq):
            pos=y(v); description=escape(f'{labels[i]} · {name}　{formatted(v)}{unit}')
            attrs=f'data-series="{j}" data-category="{i}" data-value="{v}" fill="{color}"'
            if kind=='line':
                mark=f'<circle {attrs} cx="{x(i):.2f}" cy="{pos:.2f}" r="{radius}">'
                pieces.append(mark+f'<title>{description}</title></circle>')
            else:
                bx=x(i)-slot*.325+j*bw
                pieces.append(f'<rect {attrs} x="{bx:.2f}" y="{min(pos,y(0)):.2f}" width="{bw*.88:.2f}" height="{abs(pos-y(0)):.2f}"><title>{description}</title></rect>')
            if show_values:
                tx=x(i) if kind=='line' else bx+bw*.44
                ty=pos-14 if v>=0 else pos+27
                if trend:
                    ty = pos - 31 if v >= 0 else pos + 65
                    # Move toward the open side of a slope, leaving peaks centered.
                    direction = 1 if v < 0 else -1
                    dx = math.ceil(.42 * sum(25 if c.isdigit() else 15 for c in formatted(v)))
                    if 0 < i < len(seq)-1:
                        if seq[i-1] < v < seq[i+1]:
                            tx += direction * dx
                        elif seq[i-1] > v > seq[i+1]:
                            tx -= direction * dx
                pieces.append(f'<text class="value" x="{tx:.2f}" y="{ty:.2f}" text-anchor="middle">{formatted(v)}</text>')
    legend_markup='<ul class="series-key">'+''.join(legend)+'</ul>'
    unit_markup=f'<span class="chart-unit">单位　{escape(unit)}</span>' if unit else ''
    title=escape(row.get('标题') or '数据图表')
    view = '0 -65 1680 694' if trend else '0 0 1680 618'
    composition = ' data-composition="trend"' if trend else ''
    beside = (trend and line_count(row.get('标题',''),17) == 1 and line_count(row.get('说明',''),24) <= 1
              and text_units(series[0][0]) + text_units(unit) <= 16)
    legend_pos = ' data-side-key' if beside else ''
    return (f'<figure class="adaptive-main quantitative-chart"{composition}><figcaption{legend_pos}>{legend_markup}{unit_markup}</figcaption>'
            f'<svg viewBox="{view}" role="img" aria-label="{title}"><title>{title}</title>'
            +''.join(pieces)+'</svg></figure>')
