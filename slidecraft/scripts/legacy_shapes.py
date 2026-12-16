"""Read changed group sizes from briefs that use numbered fields."""
import json
from pathlib import Path
import re
from adaptive_pages import reading_layout


CATALOG = Path(__file__).resolve().parents[1] / 'assets/templates/pure-white.json'
SCENE_CATALOG = CATALOG.parents[1] / '场景版式.json'


def field_key(slot):
    return slot['key'].split('-', 1)[1]


def primary_slot(seed):
    return next((s for s in seed['textSlots'] if s['role'] == '主标题'), None)


def variant_slots(variants):
    """Match the same editable positions used by the renderer and --inspect."""
    layouts = json.loads(CATALOG.read_text(encoding='utf-8'))['layouts']
    scenes = json.loads(SCENE_CATALOG.read_text(encoding='utf-8'))
    seeds = {entry['id']: entry['seed'] for entry in layouts}
    slots = {}
    for field, names in variants.values():
        for name, layout in names.items():
            if layout not in seeds:
                continue
            label = '四格相纸' if layout == 'scene-gallery' else name
            uses = {s['场景'] for s in scenes if label in s.get(field, ())}
            seed = seeds[layout]
            primary = primary_slot(seed)
            texts = {field_key(slot) for slot in seed['textSlots'] if slot != primary}
            images = {field_key(slot) for slot in seed['assetSlots']}
            slots[name] = (uses, texts, images)
    return slots


LISTS = {
    'three-reasons': (3, ('标题',)), 'four-questions': (4, ('标题','说明')),
    'three-checks': (3, ('标题','说明','例子')), 'topic-map': (4, ('标题','说明','例子')),
    'homepage-check': (4, ('标题',)),
}


def resize_list(row,layout, *, force=False):
    expected, keys = LISTS[layout]
    fields = row.get('文字')
    if not isinstance(fields,dict) or not fields or any(not re.fullmatch(r'text-\d+',k) for k in fields):
        return
    values = [fields[k] for k in sorted(fields,key=lambda k:int(k.split('-')[1]))]
    foot = values.pop() if layout=='homepage-check' else None
    if not values or len(values)%len(keys):
        raise ValueError('请把每项的标题、说明和例子成组增减，或直接填写条目数组')
    group = [dict(zip(keys,values[i:i+len(keys)])) for i in range(0,len(values),len(keys))]
    if not force and len(group)==expected and all(isinstance(v,str) for v in values) and not reading_layout(group,row):
        return
    row.pop('文字')
    if foot:
        row['页尾']=foot
    return group


def resize_people(row,expected):
    images=row.get('图片')
    if not isinstance(images,dict) or len(images)==expected:
        return
    if not images or any(not re.fullmatch(r'media-\d+',key) for key in images):
        raise ValueError('增减图片时按原编号填写，或把图片整理成数组')
    fields=row.pop('文字',{})
    labels={}
    for key,value in fields.items():
        match=re.fullmatch(r'text-(\d+)',key)
        if not match or int(match[1])<2:
            raise ValueError('人物图片文字编号无法与图片对应：'+key)
        number,position=divmod(int(match[1])-2,2)
        labels.setdefault(number+1,['',''])[position]=value
    figures=[]
    for key in sorted(images,key=lambda k:int(k.split('-')[1])):
        number=int(key.split('-')[1])
        img=images[key]
        img={'文件':img} if isinstance(img,str) else dict(img)
        caption=' · '.join(filter(None,labels.pop(number,[])))
        if caption:
            img['图注']='\n'.join(filter(None,[img.get('图注'),caption]))
        figures.append(img)
    row.update(版式='media-panel',图片=figures)
    if labels:
        row['正文']=[' · '.join(filter(None,labels[n])) for n in sorted(labels)]


def resize_evidence(row):
    fields=row.get('文字')
    if not isinstance(fields,dict):
        return
    headers,rows,notes={},{},{}
    for k,v in fields.items():
        header=re.fullmatch(r'field-(\d+)',k)
        record=re.fullmatch(r'row-(\d+)-(\d+)',k)
        if header:
            headers[int(header[1])]=v
        elif record:
            rows.setdefault(int(record[1]),{})[int(record[2])]=v
        else:
            notes[k]=v
    if len(headers)==5 and sorted(rows)==list(range(1,7)):
        return
    if not headers or not rows or any(set(record)!=set(headers) for record in rows.values()):
        raise ValueError('比较表的每行应与表头逐列对应')
    known={'sample-label','sample-count','benchmark-label','benchmark','benchmark-fans','dimensions-label','dimensions','excerpt-label'}
    if notes.keys()-known:
        raise ValueError('比较表里有未识别的旧文字字段')
    intro=[row.get('说明','')]
    for group in [('sample-label','sample-count'),('benchmark-label','benchmark','benchmark-fans'),('dimensions-label','dimensions'),('excerpt-label',)]:
        intro.append(' '.join(notes[k] for k in group if notes.get(k)))
    order=sorted(headers)
    row.pop('文字')
    row.update(版式='data-table',表头=[headers[k] for k in order],
               行=[[rows[n][k] for k in order] for n in sorted(rows)])
    if any(intro):
        row['说明']='　·　'.join(filter(None,intro))
