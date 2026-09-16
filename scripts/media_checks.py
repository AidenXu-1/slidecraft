#!/usr/bin/env python3
"""Structural evidence checks; does not assert that a source or claim is true."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote
import re
class Node:
 def __init__(self,tag='',attrs=None,parent=None):self.tag=tag;self.attrs=dict(attrs or []);self.parent=parent;self.children=[];self.parts=[]
 def all(self,tag=None,attr=None):
  out=[]
  for c in self.children:
   if (tag is None or c.tag==tag) and (attr is None or attr in c.attrs):out.append(c)
   out.extend(c.all(tag,attr))
  return out
 def text(self):return ' '.join(self.parts+ [c.text() for c in self.children]).strip()
 def visible_text(self):
  if self.tag in {'script','style','title','desc'} or 'hidden' in self.attrs or self.attrs.get('aria-hidden')=='true':return ''
  if self.tag=='details' and 'open' not in self.attrs:return ' '.join(n.visible_text() for n in self.children if n.tag=='summary')
  return ' '.join(self.parts+[c.visible_text() for c in self.children]).strip()
 def ancestor(self,tag=None,attr=None):
  p=self.parent
  while p:
   if (tag is None or p.tag==tag) and (attr is None or attr in p.attrs):return p
   p=p.parent
  return None
class Tree(HTMLParser):
 VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
 def __init__(self):super().__init__();self.root=Node();self.current=self.root
 def handle_starttag(self,tag,attrs):
  n=Node(tag,attrs,self.current);self.current.children.append(n)
  if tag not in self.VOID:self.current=n
 def handle_startendtag(self,tag,attrs):
  self.handle_starttag(tag,attrs)
  if tag not in self.VOID:self.handle_endtag(tag)
 def handle_endtag(self,tag):
  p=self.current
  while p.parent:
   if p.tag==tag:self.current=p.parent;return
   p=p.parent
 def handle_data(self,data):self.current.parts.append(data)
def validate_media(text,path):
 tree=Tree();tree.feed(text);root=tree.root;errors=[]
 def err(message):errors.append('媒体与证据: '+message)
 ids={}
 for n in root.all():
  if n.attrs.get('id'):
   if n.attrs['id'] in ids:err('重复 id: '+n.attrs['id'])
   ids[n.attrs['id']]=n
 for slide in root.all('section'):
  layout=slide.attrs.get('data-layout','')
  requirements={'media-single':('img',None),'media-gallery':(None,'data-gallery'),'media-video':(None,'data-video-case'),'media-chart':(None,'data-chart'),'media-table':('table',None),'media-citation':('blockquote',None),'media-references':(None,'data-reference')}
  if layout in requirements and not slide.all(*requirements[layout]):err('专项页面缺少对应内容: '+layout)
 for image in root.all('img'):
  if not (image.attrs.get('alt') or '').strip() and image.attrs.get('aria-hidden')!='true':err('图片缺少非空 alt')
  if 'e-image' in (image.attrs.get('class','') or '').split():
   if image.attrs.get('data-fit') not in {'contain','cover'}:err('信息图缺少裁切策略 data-fit')
   f=image.ancestor('figure')
   if not f or not f.all('figcaption') or not f.all('figcaption')[0].text():err('信息图缺少图注')
 for a in root.all('a'):
  href=a.attrs.get('href','') or ''
  if href.startswith('#') and unquote(href[1:]) not in ids:err('页内引用目标不存在: '+href)
 for n in root.all():
  for attr in ['aria-describedby','aria-labelledby']:
   for ref in (n.attrs.get(attr,'') or '').split():
    if ref not in ids:err(f'{attr} 目标不存在: {ref}')
 for g in root.all(attr='data-gallery'):
  kind=g.attrs['data-gallery'];count=len(g.all('figure'));expected={'dual':2,'before-after':2,'sequence':3,'mosaic':3,'series-4':4,'series-5':5}
  if kind not in expected or count!=expected.get(kind):err(f'多图数量不符: {kind} 实际 {count}')
  for f in g.all('figure'):
   if not f.all('img') or not f.all('figcaption') or not f.all('figcaption')[0].text():err('多图缺少图片或配文')
 for v in root.all('video'):
  if 'controls' not in v.attrs:err('视频缺少原生 controls')
  if 'autoplay' in v.attrs:err('视频不得自动播放')
  if not v.attrs.get('poster'):err('视频缺少封面 poster')
  if not v.attrs.get('src') and not v.all('source'):err('视频缺少真实媒体路径')
  case=v.ancestor(attr='data-video-case')
  if not case:err('视频缺少 data-video-case 案例框');continue
  if case.attrs.get('data-ratio') not in {'16:9','9:16'}:err('视频比例必须为 16:9 或 9:16')
  for attr in ['data-duration','data-video-fallback']:
   if not case.all(attr=attr):err('视频案例框缺少 '+attr)
  fall=case.all(attr='data-video-fallback')
  if fall and (not fall[0].all('img') or not fall[0].text()):err('视频静态替代须包含封面和文字摘要')
  if not v.attrs.get('aria-describedby'):err('视频缺少可读内容说明')
 for c in root.all(attr='data-chart'):
  if c.attrs.get('data-chart') not in {'bar','line','composition'}:err('未登记图表类型')
  if not c.attrs.get('data-unit'):err('图表缺少单位')
  status=c.attrs.get('data-status');content=c.visible_text()
  if status not in {'demo','verified','unverified'}:err('图表缺少资料状态')
  if status=='demo' and '演示数据' not in content:err('演示数据必须可见标注')
  if status=='unverified' and '待核对' not in content:err('未核对数据必须可见标注')
  svg=c.all('svg')
  if not svg or not svg[0].all('title') or not svg[0].all('desc'):err('图表缺少 SVG 标题或完整描述')
  if not c.attrs.get('aria-describedby') or not c.all('table'):err('图表缺少可读摘要或替代表格')
  if c.attrs.get('data-chart')=='bar' and c.attrs.get('data-baseline')!='0':err('柱状图必须从零开始')
  if c.attrs.get('data-chart')=='composition':
   try:
    values=[float(n.text()) for n in c.all('td')]
    if not values or abs(sum(values)-100)>.11:err('构成图表格数值合计必须为 100%')
   except ValueError:err('构成图数值无法读取')
  slide=c.ancestor('section')
  if not slide or not slide.all(attr='data-source'):err('图表缺少来源')
 for t in root.all('table'):
  # Apply new table contract only to new evidence layouts, preserve existing baseline checks.
  s=t.ancestor('section')
  if s and (s.attrs.get('data-layout','') or '').startswith('media-'):
   if not t.all('caption') or not t.all('caption')[0].text():err('表格缺少 caption')
   if any(h.attrs.get('scope') not in {'col','row'} for h in t.all('th')):err('表格表头缺少 scope')
 for quote in root.all('blockquote'):
  s=quote.ancestor('section')
  if s and (s.attrs.get('data-layout','') or '').startswith('media-'):
   if not quote.attrs.get('cite') or not s.all(attr='data-quote-source'):err('直接引语缺少原文或定位归属')
 for ref in root.all(attr='data-reference'):
  if not ref.all('cite') or not ref.all('a') or not ref.attrs.get('data-kind'):err('完整参考资料缺少题名、类型或原文入口')
  for field in ['data-author','data-year','data-locator']:
   value=ref.attrs.get(field)
   if not value or value not in ref.text():err('参考资料缺少可见字段: '+field)
 # CSS resources are as essential as HTML src, especially bundled fonts and paper texture.
 for raw in re.findall(r'url\(\s*[\"\']?([^\)\"\']+)',text):
  if unquote(raw).startswith(('data:','http:','https:','#')):continue
  target=path.parent/unquote(raw.split('?')[0].split('#')[0])
  if not target.is_file():err('CSS 资源不存在: '+raw)
 return errors
