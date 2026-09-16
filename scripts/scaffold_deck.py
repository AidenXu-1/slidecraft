#!/usr/bin/env python3
"""List, inspect and copy selected pages from portable presentation templates."""
from __future__ import annotations
import argparse
from html import unescape
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from urllib.parse import unquote, urlsplit, urlunsplit

SKILL_ROOT = Path(__file__).resolve().parents[1]
ASSETS = SKILL_ROOT / 'assets'
STYLES = {'midnight-launch', 'daybreak-launch', 'silver-keynote'}
KINDS = ('story', 'media')
SLIDE = re.compile(r'<section\b(?=[^>]*\bclass=["\'][^"\']*\bslide\b)[^>]*>.*?</section>', re.S | re.I)
ATTR_REF = re.compile(r'(?:src|href|poster)\s*=\s*["\']([^"\']+)["\']', re.I)
CSS_REF = re.compile(r'url\(\s*["\']?([^\)"\']+)', re.I)

def local_refs(text: str) -> list[str]:
    refs = set(ATTR_REF.findall(text) + CSS_REF.findall(text))
    return sorted(ref for ref in refs if (lambda u: not u.scheme and not u.netloc and bool(u.path))(urlsplit(unquote(ref))))

class Attributes(HTMLParser):
    def __init__(self, opening: str):
        super().__init__(); self.attrs = {}; self.feed(opening)
    def handle_starttag(self, tag, attrs):
        self.attrs = dict(attrs)

def opening_attrs(section: str) -> dict:
    return Attributes(section[:section.index('>')+1]).attrs

def template_path(style: str, kind: str) -> Path:
    if style not in STYLES or kind not in KINDS:
        raise ValueError('未知风格或模板类型')
    return ASSETS / 'templates' / (style + ('-media' if kind == 'media' else '') + '.html')

def describe(text: str) -> list[dict]:
    result = []
    for i, match in enumerate(SLIDE.finditer(text), 1):
        body = match[0]; attrs = opening_attrs(body)
        title = re.search(r'<h[12]\b[^>]*>(.*?)</h[12]>', body, re.S | re.I)
        label = re.sub(r'<[^>]*>', ' ', title[1]) if title else ''
        result.append({'page': i, 'layout': attrs.get('data-layout', attrs.get('data-sec', '')),
                       'title': ' '.join(unescape(label).split())})
    return result

def page_numbers(value: str | None, count: int) -> list[int]:
    if value is None: return list(range(1, count+1))
    result = []
    for item in value.split(','):
        if not re.fullmatch(r'\d+(?:-\d+)?', item.strip()): raise ValueError('页码使用 1,3,5-7 格式')
        ends = [int(x) for x in item.strip().split('-')]
        first, last = ends[0], ends[-1]
        if first < 1 or last > count or last < first: raise ValueError(f'页码超出 1—{count} 或范围倒置: {item}')
        for number in range(first, last+1):
            if number in result: raise ValueError(f'页码重复: {number}')
            result.append(number)
    return result

def select_pages(text: str, requested: list[int]) -> tuple[str, list[int]]:
    matches = list(SLIDE.finditer(text))
    if not matches: raise ValueError('模板没有页面')
    owners = {}
    for i, match in enumerate(matches, 1):
        for ident in re.findall(r'\bid=["\']([^"\']+)', match[0]): owners[ident] = i
    selected = list(requested)
    # Retain referenced pages so selecting a quotation cannot break its reference link.
    for number in selected:
        for ident in re.findall(r'href=["\']#([^"\']+)', matches[number-1][0]):
            owner = owners.get(unquote(ident))
            if owner and owner not in selected: selected.append(owner)
    aliases = {opening_attrs(matches[n-1][0])['id']: f'slide-{i:02}' for i,n in enumerate(selected,1)}
    sections = []
    for i, n in enumerate(selected, 1):
        section = matches[n-1][0]
        opening, body = section.split('>', 1)
        opening = re.sub(r'\bid=["\'][^"\']+["\']', f'id="slide-{i:02}"', opening, count=1)
        opening = re.sub(r'\bdata-slide=["\'][^"\']+["\']', f'data-slide="{i}"', opening, count=1)
        opening = re.sub(r'\baria-hidden=["\'][^"\']+["\']', f'aria-hidden="{str(i != 1).lower()}"', opening, count=1)
        def active(m):
            classes = [c for c in m[1].split() if c != 'active']
            if i == 1: classes.append('active')
            return 'class="' + ' '.join(classes) + '"'
        opening = re.sub(r'\bclass=["\']([^"\']+)["\']', active, opening, count=1)
        body = re.sub(r'(<(?:span|div)\b[^>]*class=["\'][^"\']*\bfooter-count\b[^"\']*["\'][^>]*>).*?(</(?:span|div)>)',
                      lambda m:m[1]+f'{i:02} / {len(selected):02}'+m[2], body, flags=re.S)
        sections.append(opening+'>'+body)
    # The template's outer shell and CSS/JS remain intact.
    if any(text[a.end():b.start()].strip() for a,b in zip(matches,matches[1:])):
        raise ValueError('模板页面之间存在独立内容，不能自动提取')
    result = text[:matches[0].start()] + '\n'.join(sections) + text[matches[-1].end():]
    result = re.sub(r'(href=["\']#)([^"\']+)(["\'])',
                    lambda m:m[1]+aliases.get(m[2],m[2])+m[3], result)
    chapters = list(dict.fromkeys(opening_attrs(s).get('data-sec','') for s in sections))
    if 'id="chapter"' in result:
        from html import escape
        options = ''.join('<option>'+escape(c)+'</option>' for c in chapters)
        result = re.sub(r'(<select\b[^>]*id="chapter"[^>]*>).*?(</select>)', lambda m:m[1]+options+m[2], result, flags=re.S)
    return result, selected

def resources(text: str, template: Path) -> tuple[str, dict[Path, Path]]:
    planned = {}
    def collect(source: Path):
        source = source.resolve()
        try: relative = source.relative_to(ASSETS.resolve())
        except ValueError: raise ValueError(f'资源越出 assets 范围: {source}')
        if not source.is_file(): raise FileNotFoundError(f'缺少资源: {source}')
        if relative in planned: return
        planned[relative] = source
        if source.suffix in {'.html','.css'}:
            for ref in local_refs(source.read_text()):
                collect(source.parent / urlsplit(unquote(ref)).path)
    for ref in local_refs(text):
        parsed = urlsplit(unquote(ref)); source = (template.parent / parsed.path).resolve()
        collect(source)
        relative = source.relative_to(ASSETS.resolve())
        portable = urlunsplit(('', '', (Path('assets')/relative).as_posix(), parsed.query, parsed.fragment))
        text = text.replace(ref, portable)
    if any(p.parts[0]=='fonts' for p in planned):
        for license_path in (ASSETS/'fonts').glob('*.txt'): collect(license_path)
    return text, planned

def scaffold(style: str, output: Path, force: bool = False, example: str | None = None,
             *, kind: str = 'story', pages: str | None = None) -> list[Path]:
    # Preserve the previous command flag for existing callers; it selects the current media template.
    if example not in {None,'media-evidence'}: raise ValueError('未知媒体模板')
    if example: kind='media'
    template = template_path(style, kind)
    source = template.read_text()
    requested = page_numbers(pages, len(describe(source)))
    text, selected = select_pages(source, requested)
    text, planned = resources(text, template)  # Validate every resource before touching the output.
    if output.is_symlink(): raise ValueError('输出目录不能是符号链接')
    output = output.resolve()
    if output == SKILL_ROOT or output in SKILL_ROOT.parents or output.is_relative_to(SKILL_ROOT):
        raise ValueError('输出目录不能覆盖 Skill 或其上级目录')
    if output.exists() and not output.is_dir(): raise FileExistsError(f'输出位置不是目录: {output}')
    if output.exists() and any(output.iterdir()) and not force:
        raise FileExistsError(f'输出目录已有内容: {output}；确认覆盖后使用 --force')
    output.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.deck-stage-',dir=output.parent))
    backup = None
    try:
        if output.exists(): shutil.copytree(output,stage,dirs_exist_ok=True,symlinks=True)
        for relative, src in planned.items():
            target = stage/'assets'/relative
            # Do not follow pre-existing output symlinks when replacing files.
            if target.is_symlink() or any(p.is_symlink() for p in target.parents if p != stage and p.is_relative_to(stage)):
                raise ValueError('输出资源路径含符号链接')
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,target)
        index=stage/'index.html'
        if index.is_symlink(): raise ValueError('输出入口不能是符号链接')
        index.write_text(text,encoding='utf-8')
        if output.exists():
            backup=Path(tempfile.mkdtemp(prefix='.deck-previous-',dir=output.parent));backup.rmdir();output.rename(backup)
        try: stage.rename(output)
        except OSError:
            if backup: backup.rename(output);backup=None
            raise
        if backup: shutil.rmtree(backup)
    finally:
        if stage.exists(): shutil.rmtree(stage)
    return [output/'index.html', *[output/'assets'/p for p in sorted(planned)]]

def main() -> int:
    parser=argparse.ArgumentParser(description='查看模板目录、提取页面并创建可携带的演示')
    parser.add_argument('--style',required=True,choices=sorted(STYLES))
    parser.add_argument('--kind',choices=KINDS)
    parser.add_argument('--list',action='store_true',help='只显示页码、版式与标题')
    parser.add_argument('--pages',help='选页，如 1,3,5-7')
    parser.add_argument('--inspect',action='store_true',help='只输出选中页面内容，不读取整份样式与脚本')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--example',choices=['media-evidence'],help=argparse.SUPPRESS)
    parser.add_argument('--force',action='store_true')
    args=parser.parse_args()
    try:
        kind='media' if args.example else (args.kind or 'story')
        if args.list:
            if args.output or args.inspect: raise ValueError('--list 不能与输出或页面查看同时使用')
            for group in ([kind] if args.kind or args.example else KINDS):
                print(f'[{group}]')
                for page in describe(template_path(args.style,group).read_text()):
                    print(f"{page['page']:02} | {page['layout']} | {page['title']}")
        elif args.inspect:
            if args.output or not args.pages: raise ValueError('--inspect 需要 --pages，且不能同时创建文件')
            text=template_path(args.style,kind).read_text();matches=list(SLIDE.finditer(text))
            for n in page_numbers(args.pages,len(matches)): print(matches[n-1][0])
        else:
            if not args.output: raise ValueError('创建演示需要 --output')
            created=scaffold(args.style,args.output,args.force,args.example,kind=kind,pages=args.pages)
            actual=len(describe(created[0].read_text()))
            print(f'CREATED style={args.style} kind={kind} pages={actual} files={len(created)} output={created[0]}')
    except (ValueError,OSError) as exc:
        print(f'FAIL: {exc}',file=sys.stderr);return 1
    return 0

if __name__=='__main__':sys.exit(main())
