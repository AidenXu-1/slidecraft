#!/usr/bin/env python3
"""Build or check a portable 16:9 deck from its retained brief."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

import course_pages
import chart_variants
import white_deck
import outline


def show_page_order(pages):
    """Preview the reading order, chosen composition and authored emphasis without writing a deck."""
    names = {style['id']: style['name'] for style in white_deck.public_layouts()}
    for i, row in enumerate(pages, 1):
        layout = row['版式']
        name = row.get('图文样式') or row.get('要点样式') or names.get(layout, layout)
        if row.get('重点样式') == '海报':
            name = '图文海报' if row.get('主题图') else '重点文字海报'
        elif layout == 'chapter-break':
            name = '编号章页' if row.get('章号') else '居中标题'
        elif name == outline.GALLERY_VARIANT:
            name = '四格相纸'
        elif layout == 'data-chart':
            kind = row.get('图形')
            name = kind if kind in chart_variants.LIMITS else {'折线': '折线图', '柱图': '柱图'}.get(kind, name)
        elif layout == 'project-milestones' and row.get('节点类型') == '序号' and not row.get('里程碑样式'):
            name = '编号步骤'
        elif layout == 'relationship-diagram':
            name = row.get('关系', '关系') + '图'
        elif layout == 'point-summary' and row.get('页尾'):
            name = '横排要点与收尾句'
        parts = list(dict.fromkeys(str(v) for v in (row.get('标题'), row.get('场景'), name) if v))
        for key in ('强调词', '重点列', '重点指标'):
            if row.get(key):
                parts.append(f'{key}「{row[key]}」')
        for key, field in (('重点节点', '里程碑'), ('重点步骤', '成果'), ('重点阶段', '阶段')):
            if row.get(key) and row.get(field):
                item = row[field][row[key] - 1]
                focus = item.get('事件') or item.get('标题') or item.get('说明') or row[key]
                parts.append(f'{key}「{focus}」')
        if row.get('页尾'):
            parts.append(row['页尾'])
        if row.get('出处'):
            parts.append(f'出处「{row["出处"]}」')
        print(f'{i:02d}  ' + '  ·  '.join(' '.join(str(p).splitlines()) for p in parts if p))


def make_deck(brief_path, output, source_brief=None, *, show_plan=False):
    html, assets, brief, notices = white_deck.render(brief_path,source_brief)
    if show_plan:
        show_page_order(brief['页面'])
    if output is None:
        return len(brief['页面']), notices
    output = output.resolve()
    skill = white_deck.SKILL_ROOT
    if output == skill or output in skill.parents or skill in output.parents:
        raise ValueError('成品目录请放在 Skill 外')
    if output.exists():
        raise ValueError(f'请选择新的成品目录：{output}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.paper-deck-', dir=output.parent) as temp:
        stage = Path(temp) / 'deck'
        stage.mkdir()
        for relative, source in sorted(assets.items()):
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        (stage / 'index.html').write_text(html, encoding='utf-8')
        (stage / 'brief.json').write_text(json.dumps(brief, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        if output.exists():
            raise ValueError(f'成品目录已被创建：{output}')
        stage.rename(output)
    return len(brief['页面']), notices


def check_deck(output):
    output = output.resolve()
    html, assets, brief, notices = white_deck.render(output / 'brief.json')
    problems = []
    if not (output / 'index.html').is_file():
        problems.append('缺少 index.html')
    elif (output / 'index.html').read_text(encoding='utf-8') != html:
        problems.append('成品与内容清单重出的画面不一致，请定位改动并从清单重新出稿')
    for relative, source in sorted(assets.items()):
        target = output / relative
        if not target.is_file():
            problems.append(f'成品缺少素材：{relative}')
        elif target.resolve() != source.resolve() and course_pages.file_digest(target) != course_pages.file_digest(source):
            problems.append(f'随包素材与模板不一致：{relative}')
    if problems:
        raise ValueError('\n'.join(problems))
    return len(brief['页面']), len(assets), notices


def main():
    parser = argparse.ArgumentParser(description='浏览版式、生成演示、从清单复查成品')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--list', action='store_true', help='列出常用版式和适用场景')
    mode.add_argument('--inspect', help='按版式标识、名称或编号查看清单示例')
    mode.add_argument('--brief', type=Path, help='输入清单。省略 --output 时仅预检')
    mode.add_argument('--outline',type=Path,help='从 Markdown 或 JSON 提纲自动选版，预览选版或直接生成')
    mode.add_argument('--check', type=Path, help='核对成品文件夹能否从其中的 brief.json 重出')
    parser.add_argument('--output', type=Path, help='新的成品文件夹')
    args = parser.parse_args()
    if args.output and not (args.brief or args.outline):
        parser.error('--output 与 --brief 或 --outline 一起使用')
    try:
        if args.list:
            for layout in white_deck.public_layouts():
                scenes = '、'.join(layout['scenes'])
                print(f'{layout["id"]} | {layout["name"]} | {scenes}')
        elif args.inspect:
            layout = white_deck.get_layout(args.inspect, white_deck.all_layouts())
            print(json.dumps(white_deck.inspect(layout), ensure_ascii=False, indent=2))
        elif args.check:
            pages, assets, notices = check_deck(args.check)
            for notice in notices:
                print('排版复核：' + notice)
            print(f'重出核对通过。{pages} 页，{assets} 个素材文件。实际播放与视觉质量需查看成品。')
        else:
            source = outline.read(args.outline) if args.outline else None
            pages, notices = make_deck(args.brief or args.outline, args.output, source, show_plan=bool(args.outline))
            for notice in notices:
                print('排版复核：' + notice)
            print(f'已生成 {pages} 页。{args.output / "index.html"}' if args.output else f'{pages} 页清单预检通过。')
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
