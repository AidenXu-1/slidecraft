#!/usr/bin/env python3
"""Static structural validation for HTML Deck Studio outputs."""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse
from media_checks import validate_media


class DeckParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.doctype = False
        self.lang = ""
        self.has_charset = False
        self.has_viewport = False
        self.slides: list[dict[str, object]] = []
        self.refs: list[str] = []
        self._slide_stack: list[tuple[int, int]] = []
        self._section_depth = 0

    def handle_decl(self, decl: str) -> None:
        if decl.lower().strip() == "doctype html":
            self.doctype = True

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = {key: value or "" for key, value in attrs_list}
        classes = set(attrs.get("class", "").split())

        if tag == "section":
            self._section_depth += 1

        if tag == "html":
            self.lang = attrs.get("lang", "")
        if tag == "meta" and attrs.get("charset", "").lower() == "utf-8":
            self.has_charset = True
        if tag == "meta" and attrs.get("name", "").lower() == "viewport":
            self.has_viewport = True

        if "slide" in classes:
            self.slides.append({
                "id": attrs.get("id", ""),
                "data_slide": attrs.get("data-slide", ""),
                "classes": classes,
                "meta_rows": 0,
                "gradient_spans": 0,
                "highlight_cards": 0,
                "data_layout": attrs.get("data-layout", ""),
                "slide_labels": 0,
                "pads": 0,
                "data_sec": attrs.get("data-sec", ""),
                "aria_hidden": attrs.get("aria-hidden", ""),
            })
            self._slide_stack.append((len(self.slides) - 1, self._section_depth))
        elif self._slide_stack and "meta-row" in classes:
            slide = self.slides[self._slide_stack[-1][0]]
            slide["meta_rows"] = int(slide["meta_rows"]) + 1
        elif self._slide_stack and ({"gradient", "gradient-text"} & classes):
            slide = self.slides[self._slide_stack[-1][0]]
            slide["gradient_spans"] = int(slide["gradient_spans"]) + 1
        elif self._slide_stack and "card" in classes and "today" in classes:
            slide = self.slides[self._slide_stack[-1][0]]
            slide["highlight_cards"] = int(slide["highlight_cards"]) + 1
        elif self._slide_stack and "slide-label" in classes:
            slide = self.slides[self._slide_stack[-1][0]]
            slide["slide_labels"] = int(slide["slide_labels"]) + 1
        elif self._slide_stack and "pad" in classes:
            slide = self.slides[self._slide_stack[-1][0]]
            slide["pads"] = int(slide["pads"]) + 1

        for attr in ("src", "href", "poster"):
            ref = attrs.get(attr, "").strip()
            if ref:
                self.refs.append(ref)

    def handle_endtag(self, tag: str) -> None:
        if tag == "section":
            if self._slide_stack and self._slide_stack[-1][1] == self._section_depth:
                self._slide_stack.pop()
            self._section_depth = max(0, self._section_depth - 1)


def is_external_or_embedded(ref: str) -> bool:
    scheme = urlparse(ref).scheme.lower()
    return ref.startswith("#") or scheme in {"http", "https", "data", "mailto", "tel", "javascript"} or ref.startswith("//")


def strip_markup(fragment: str) -> str:
    return unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def cjk_count(value: str) -> int:
    return len(re.findall(r"[\u3400-\u9fff]", value))


def class_tokens(fragment: str) -> list[set[str]]:
    return [set(value.split()) for value in re.findall(r'class\s*=\s*["\']([^"\']*)["\']', fragment, flags=re.IGNORECASE)]


def count_class(fragment: str, class_name: str) -> int:
    return sum(class_name in classes for classes in class_tokens(fragment))


class ClassTextCollector(HTMLParser):
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self, class_name: str) -> None:
        super().__init__(convert_charrefs=True)
        self.class_name = class_name
        self.stack: list[str] = []
        self.active: list[dict[str, object]] = []
        self.values: list[str] = []

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = {key: value or "" for key, value in attrs_list}
        classes = set(attrs.get("class", "").split())
        if tag not in self.VOID_TAGS:
            self.stack.append(tag)
            if self.class_name in classes:
                self.active.append({"tag": tag, "depth": len(self.stack), "parts": []})

    def handle_data(self, data: str) -> None:
        for item in self.active:
            parts = item["parts"]
            assert isinstance(parts, list)
            parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        depth = len(self.stack)
        completed = [item for item in self.active if item["tag"] == tag and item["depth"] == depth]
        for item in completed:
            parts = item["parts"]
            assert isinstance(parts, list)
            self.values.append(unescape("".join(str(part) for part in parts)).strip())
            self.active.remove(item)
        if self.stack:
            if self.stack[-1] == tag:
                self.stack.pop()
            elif tag in self.stack:
                reverse_index = self.stack[::-1].index(tag)
                del self.stack[len(self.stack) - reverse_index - 1 :]


def texts_for_class(fragment: str, class_name: str) -> list[str]:
    collector = ClassTextCollector(class_name)
    collector.feed(fragment)
    return collector.values


def slide_fragments(text: str) -> list[tuple[str, str]]:
    return re.findall(
        r'(<section\b[^>]*class\s*=\s*["\'][^"\']*\bslide\b[^"\']*["\'][^>]*>)(.*?)</section>',
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )


def visible_text(fragment: str) -> str:
    fragment = re.sub(r"<(?:style|script)\b.*?</(?:style|script)>", "", fragment, flags=re.IGNORECASE | re.DOTALL)
    return strip_markup(fragment)


def validate(path: Path, style: str, expected_slides: int | None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    if not path.is_file():
        return [f"文件不存在: {path}"], warnings

    text = path.read_text(encoding="utf-8")
    parser = DeckParser()
    try:
        parser.feed(text)
    except Exception as exc:  # HTMLParser gives useful best-effort parsing.
        errors.append(f"HTML 解析失败: {exc}")
        return errors, warnings

    if not parser.doctype:
        errors.append("缺少 <!DOCTYPE html>")
    if not parser.lang.lower().startswith("zh"):
        warnings.append("html lang 未声明为中文；若内容并非中文可忽略")
    if not parser.has_charset:
        errors.append("缺少 UTF-8 charset")
    if not parser.has_viewport:
        errors.append("缺少 viewport meta")
    if not parser.slides:
        errors.append("没有找到 class=slide 的页面")

    if expected_slides is not None and len(parser.slides) != expected_slides:
        errors.append(f"页数不符: 期望 {expected_slides}，实际 {len(parser.slides)}")

    fragments = slide_fragments(text)
    if len(fragments) != len(parser.slides):
        errors.append(f"slide 结构无法完整分段: 解析到 {len(parser.slides)} 页，提取到 {len(fragments)} 页")

    active_count = sum("active" in slide["classes"] for slide in parser.slides)
    if parser.slides and active_count != 1:
        errors.append(f"初始 active 页面必须恰好 1 个，实际 {active_count}")

    ids = [str(slide["id"]) for slide in parser.slides]
    if any(not slide_id for slide_id in ids):
        errors.append("每个 slide 都必须有唯一 id")
    elif len(ids) != len(set(ids)):
        errors.append("slide id 存在重复")

    for index, slide in enumerate(parser.slides, start=1):
        expected_id = f"slide-{index:02d}"
        if slide["id"] != expected_id:
            warnings.append(f"第 {index} 页 id 建议为 {expected_id}，实际为 {slide['id'] or '(空)'}")
        if str(slide["data_slide"]) != str(index):
            errors.append(f"{slide['id'] or f'第 {index} 页'} 的 data-slide 应为 {index}")
        if style == "midnight-launch":
            if int(slide["meta_rows"]) != 2:
                errors.append(f"{slide['id'] or f'第 {index} 页'} 必须恰好包含顶部和底部两条 meta-row")
            if int(slide["highlight_cards"]) > 1:
                errors.append(f"{slide['id'] or f'第 {index} 页'} 高亮卡片超过一张")
            layout = str(slide["data_layout"]).strip().lower()
            allowed_layouts = {"cover", "two-column", "grid", "flow", "tabular", "dramatic", "closing", "media-single", "media-gallery", "media-video", "media-chart", "media-table", "media-citation", "media-references"}
            if layout not in allowed_layouts:
                errors.append(f"{slide['id'] or f'第 {index} 页'} 缺少有效 data-layout")

            if index <= len(fragments):
                opening, body_html = fragments[index - 1]
                slide_html = opening + body_html
                label = str(slide["id"]) or f"第 {index} 页"
                gradient_texts = texts_for_class(body_html, "gradient") or texts_for_class(body_html, "gradient-text")
                max_gradients = 2 if layout == "dramatic" else 1
                if len(gradient_texts) > max_gradients:
                    errors.append(f"{label} 渐变焦点超过 {max_gradients} 个")
                for gradient_text in gradient_texts:
                    length = cjk_count(gradient_text)
                    if length < 3 or length > 8:
                        errors.append(f"{label} 渐变词应为 3—8 个汉字: {gradient_text}")

                animated = sum(
                    bool({"item", "item-scale", "item-line"} & classes)
                    for classes in class_tokens(body_html)
                )
                if animated > 5:
                    errors.append(f"{label} 顶层动画组超过 5 个: {animated}")

                title_match = re.search(r"<h[12]\b[^>]*>(.*?)</h[12]>", body_html, flags=re.IGNORECASE | re.DOTALL)
                title_chars = cjk_count(strip_markup(title_match.group(1))) if title_match else 0
                total_chars = cjk_count(visible_text(body_html))
                subheads = texts_for_class(body_html, "h-sub")
                subhead_chars = max((cjk_count(value) for value in subheads), default=0)

                if layout == "cover":
                    if title_chars > 8:
                        errors.append(f"{label} Cover 主标超过 8 个汉字: {title_chars}")
                    if subhead_chars > 30:
                        errors.append(f"{label} Cover 副标超过 30 个汉字: {subhead_chars}")
                    if total_chars > 60:
                        errors.append(f"{label} Cover 总中文超过 60 字: {total_chars}")
                elif layout == "two-column":
                    if title_chars > 16:
                        errors.append(f"{label} Two-column 主标超过 16 个汉字: {title_chars}")
                    if total_chars > 200:
                        errors.append(f"{label} Two-column 总中文超过 200 字: {total_chars}")
                    for item_text in texts_for_class(body_html, "number-item"):
                        if cjk_count(item_text) > 20:
                            errors.append(f"{label} 编号项超过 20 个汉字: {item_text}")
                elif layout == "grid":
                    cards = count_class(body_html, "card")
                    if cards not in {3, 4, 5, 10}:
                        errors.append(f"{label} Grid 卡片数应为 3—5 或 10，实际 {cards}")
                    if count_class(body_html, "page-number") != 1:
                        errors.append(f"{label} Grid 应恰好包含一个装饰大数字")
                    if title_chars > 16:
                        errors.append(f"{label} Grid 主标超过 16 个汉字: {title_chars}")
                    if total_chars > 250:
                        errors.append(f"{label} Grid 总中文超过 250 字: {total_chars}")
                    for card_text in texts_for_class(body_html, "card"):
                        if cjk_count(card_text) > 30:
                            errors.append(f"{label} 单张卡片超过 30 个汉字")
                elif layout == "flow":
                    nodes = count_class(body_html, "flow-node")
                    arrows = count_class(body_html, "arrow")
                    if nodes < 3 or nodes > 5:
                        errors.append(f"{label} Flow 节点应为 3—5 个，实际 {nodes}")
                    if arrows != max(0, nodes - 1):
                        errors.append(f"{label} Flow 箭头数应比节点少 1，实际节点 {nodes}、箭头 {arrows}")
                elif layout == "tabular":
                    columns = len(re.findall(r"<th\b", body_html, flags=re.IGNORECASE))
                    if columns < 2 or columns > 4:
                        errors.append(f"{label} Tabular 列数应为 2—4，实际 {columns}")
                elif layout == "dramatic":
                    if title_chars > 12:
                        errors.append(f"{label} Dramatic 主标超过 12 个汉字: {title_chars}")
                    if subhead_chars > 30:
                        errors.append(f"{label} Dramatic 副标超过 30 个汉字: {subhead_chars}")
                    if total_chars > 80:
                        errors.append(f"{label} Dramatic 总中文超过 80 字: {total_chars}")
                    if count_class(body_html, "compare-cell") != 2:
                        errors.append(f"{label} Dramatic 必须包含反例 / 正例两个 compare-cell")
                elif layout == "closing":
                    if count_class(body_html, "cta") > 3:
                        errors.append(f"{label} Closing CTA 不得超过三个")
                    if count_class(body_html, "visual") != 1:
                        errors.append(f"{label} Closing 示例必须包含一个标准 visual")
                    images = re.findall(r"<img\b([^>]*)>", body_html, flags=re.IGNORECASE | re.DOTALL)
                    if len(images) != 1:
                        errors.append(f"{label} Closing 示例必须包含一张真实图片")
                    elif not re.search(r'alt\s*=\s*["\'][^"\']+["\']', images[0], flags=re.IGNORECASE):
                        errors.append(f"{label} visual 图片缺少非空 alt")

                number_rules = {
                    "number": r"\d{2}",
                    "ring": r"\d{2}",
                    "page-number": r"\d{2}",
                    "card-index": r"\d{2}\s*/\s*\d{2}",
                    "footer-count": r"\d{2}\s*/\s*\d{2}",
                }
                for class_name, pattern in number_rules.items():
                    for value in texts_for_class(body_html, class_name):
                        if not re.fullmatch(pattern, value.strip()):
                            errors.append(f"{label} {class_name} 必须使用两位数格式: {value}")

                if re.search(r"[\U0001F300-\U0001FAFF]", visible_text(body_html)):
                    errors.append(f"{label} 含有 Emoji 装饰")
        if style == "daybreak-launch":
            label = str(slide["id"]) or f"第 {index} 页"
            if int(slide["slide_labels"]) != 1:
                errors.append(f"{label} 应恰好包含一个 slide-label")
            layout = str(slide["data_layout"]).strip().lower()
            allowed_layouts = {"cover", "thesis", "palette", "editorial-list", "stepped-flow", "closing", "media-single", "media-gallery", "media-video", "media-chart", "media-table", "media-citation", "media-references"}
            if layout not in allowed_layouts:
                errors.append(f"{label} 缺少有效 data-layout")

            if index <= len(fragments):
                _opening, body_html = fragments[index - 1]
                gradient_count = count_class(body_html, "gradient") + count_class(body_html, "gradient-soft")
                if gradient_count > 1:
                    errors.append(f"{label} 渐变焦点超过一个")

                title_match = re.search(r"<h[12]\b[^>]*>(.*?)</h[12]>", body_html, flags=re.IGNORECASE | re.DOTALL)
                title_chars = cjk_count(strip_markup(title_match.group(1))) if title_match else 0
                if title_chars > 18:
                    errors.append(f"{label} 大标题超过 18 个汉字: {title_chars}")

                bloom_count = count_class(body_html, "paper-bloom")
                if layout in {"cover", "closing"}:
                    if bloom_count != 1:
                        errors.append(f"{label} 必须恰好包含一个 paper-bloom")
                elif bloom_count:
                    errors.append(f"{label} 非封面或收尾页不应使用 paper-bloom")

                if layout == "thesis":
                    if count_class(body_html, "thesis-index") != 1 or count_class(body_html, "thesis-rule") != 1:
                        errors.append(f"{label} 偏轴判断页必须包含大编号与纵向细线")
                    if count_class(body_html, "thesis-notes") != 1:
                        errors.append(f"{label} 偏轴判断页必须包含一组短关键词")
                elif layout == "palette":
                    swatches = count_class(body_html, "swatch")
                    if swatches < 3 or swatches > 5:
                        errors.append(f"{label} 配色谱系应包含 3—5 个样本，实际 {swatches}")
                elif layout == "editorial-list":
                    if count_class(body_html, "editorial-list") != 1:
                        errors.append(f"{label} 层级页必须使用编号式 editorial-list")
                    rows = count_class(body_html, "editorial-row")
                    if rows != 4:
                        errors.append(f"{label} editorial-list 应包含四条 editorial-row，实际 {rows}")
                    if count_class(body_html, "featured") != 1:
                        errors.append(f"{label} editorial-list 必须恰好高亮一条")
                elif layout == "stepped-flow":
                    steps = count_class(body_html, "step-item")
                    if steps < 3 or steps > 4:
                        errors.append(f"{label} 阶梯路径应包含 3—4 个 step-item，实际 {steps}")
                    for value in texts_for_class(body_html, "step-mark"):
                        if not re.fullmatch(r"\d{2}", value.strip()):
                            errors.append(f"{label} step-mark 必须使用两位数格式: {value}")
                    if count_class(body_html, "ring"):
                        errors.append(f"{label} 暖调宣纸风禁止圆形流程节点")
        if style == "silver-keynote":
            if int(slide["pads"]) != 1:
                errors.append(f"{slide['id'] or f'第 {index} 页'} 应恰好包含一个 pad 内容骨架")
            if not str(slide["data_sec"]).strip():
                errors.append(f"{slide['id'] or f'第 {index} 页'} 缺少 data-sec 章节标签")

    required_interaction_tokens = ["ArrowRight", "ArrowLeft", "Home", "End", "location.hash"]
    for token in required_interaction_tokens:
        if token not in text:
            errors.append(f"交互缺少必要标记: {token}")
    if "prefers-reduced-motion" not in text:
        errors.append("缺少 prefers-reduced-motion 处理")
    if not re.search(r"16\s*/\s*9|16\s*\/\s*9|100vh\s*\*\s*16\s*/\s*9", text):
        errors.append("未检测到 16:9 舞台约束")

    checked_refs: set[str] = set()
    for ref in parser.refs:
        clean_ref = unquote(ref.split("?", 1)[0].split("#", 1)[0])
        if not clean_ref or is_external_or_embedded(ref) or clean_ref in checked_refs:
            continue
        checked_refs.add(clean_ref)
        target = (path.parent / clean_ref).resolve()
        if not target.exists():
            errors.append(f"本地资源不存在: {clean_ref}")

    load_refs = re.findall(r'(?:src|poster)\s*=\s*["\']([^"\']+)["\']', text, flags=re.I)
    load_refs += re.findall(r'url\(\s*["\']?([^\)"\']+)', text, flags=re.I)
    remote_refs = sorted({ref for ref in load_refs if urlparse(ref).scheme.lower() in {"http", "https"}})
    if remote_refs:
        warnings.append(f"检测到 {len(remote_refs)} 个远程资源；离线打开时可能回退")

    for index, title_html in enumerate(re.findall(r'<h[1-6]\b[^>]*>(.*?)</h[1-6]>', text, flags=re.I | re.S), 1):
        title_text = unescape(re.sub(r"<[^>]+>", "", title_html)).strip()
        if any(unicodedata.category(ch).startswith("P") and ch not in "？?《》" for ch in title_text):
            errors.append(f"第 {index} 个大标题含标点（仅允许问号与书名号）: {title_text}")

    if style == "midnight-launch":
        style_requirements = {
            "纯黑背景 token": r"--bg\s*:\s*#000000",
            "高亮主文字 token": r"--ink\s*:\s*#f5f5f7",
            "三档低对比文字 token": r"--ink-dim\s*:\s*rgba\(245\s*,\s*245\s*,\s*247\s*,\s*0\.55\).*--ink-faint\s*:\s*rgba\(245\s*,\s*245\s*,\s*247\s*,\s*0\.28\).*--ink-ghost\s*:\s*rgba\(245\s*,\s*245\s*,\s*247\s*,\s*0\.12\)",
            "主蓝强调色": r"--accent-1\s*:\s*#6e8cff",
            "紫色强调色": r"--accent-2\s*:\s*#b18cff",
            "粉色收尾强调色": r"--accent-3\s*:\s*#ff8ec7",
            "四档间距 token": r"--gap-xs\s*:\s*clamp\(8px\s*,\s*0\.8vw\s*,\s*14px\).*--gap-sm\s*:\s*clamp\(12px\s*,\s*1\.2vw\s*,\s*22px\).*--gap-md\s*:\s*clamp\(20px\s*,\s*2vw\s*,\s*36px\).*--gap-lg\s*:\s*clamp\(40px\s*,\s*4vw\s*,\s*80px\)",
            "标准白紫蓝渐变": r"linear-gradient\(135deg\s*,\s*#ffffff\s+0%\s*,\s*#b18cff\s+55%\s*,\s*#6e8cff\s+100%\s*\)",
            "收尾白紫蓝粉渐变": r"linear-gradient\(135deg\s*,\s*#ffffff\s+0%\s*,\s*#b18cff\s+38%\s*,\s*#6e8cff\s+70%\s*,\s*#ff8ec7\s+100%\s*\)",
            "钉钉进步体本地字体": r"DingTalk-JinBuTi\.ttf",
            "钉钉进步体字体声明": r"@font-face\s*\{[^}]*font-family\s*:\s*[\"']DingTalk JinBuTi[\"']",
            "左上蓝色氛围光": r"radial-gradient\(ellipse\s+60%\s+50%\s+at\s+18%\s+20%\s*,\s*rgba\(110\s*,\s*140\s*,\s*255\s*,\s*0\.10\)",
            "右下紫色氛围光": r"radial-gradient\(ellipse\s+55%\s+50%\s+at\s+85%\s+85%\s*,\s*rgba\(177\s*,\s*140\s*,\s*255\s*,\s*0\.08\)",
            "轻噪点纹理": r"feTurbulence[^>]*fractalNoise",
            "标准页面内边距": r"padding\s*:\s*5\.5%\s+7%",
            "中文主标 900 字重": r"font-weight\s*:\s*900",
            "英文数字 200 字重": r"\.h-display\s*\{[^}]*font-weight\s*:\s*200",
            "装饰数字标准": r"\.page-number\s*\{[^}]*font-family\s*:\s*var\(--font-en\)[^}]*font-weight\s*:\s*200[^}]*font-size\s*:\s*clamp\(60px\s*,\s*6\.5vw\s*,\s*120px\)",
            "18px 卡片圆角": r"--radius-card\s*:\s*18px",
            "24px 图片圆角": r"--radius-card-lg\s*:\s*24px",
            "圆角胶囊": r"--radius-pill\s*:\s*999px",
            "弥散卡片阴影 token": r"--shadow-card\s*:\s*0\s+30px\s+80px[^;]*0\s+0\s+60px[^;]*inset\s+0\s+1px\s+0",
            "统一舞台缓动": r"--ease-stage\s*:\s*cubic-bezier\(\s*0?\.22\s*,\s*1\s*,\s*0?\.36\s*,\s*1\s*\)",
            "fadeUp 动画": r"@keyframes\s+fadeUp",
            "scaleIn 动画": r"@keyframes\s+scaleIn",
            "expandLine 动画": r"@keyframes\s+expandLine",
            "200—300ms hover 过渡": r"transition\s*:[^;]*240ms\s+var\(--ease-stage\)",
            "hover 状态": r"@media\s*\(hover\s*:\s*hover\).*\.pill:hover",
            "标准竖图比例": r"\.visual\s*\{[^}]*aspect-ratio\s*:\s*3\s*/\s*5",
            "标准图片行为": r"\.visual\s+img\s*\{[^}]*object-fit\s*:\s*cover",
            "细箭头": r"\.arrow\s+path\s*\{[^}]*stroke-width\s*:\s*1\.2",
            "精确主标题字重": r"\.h-title\s*\{[^}]*font-weight\s*:\s*900",
            "精确页面标题字重": r"\.h-section\s*\{[^}]*font-weight\s*:\s*900",
            "精确戏剧标题字重": r"\.h-dramatic\s*\{[^}]*font-weight\s*:\s*900",
        }
        for label, pattern in style_requirements.items():
            if not re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL):
                errors.append(f"暗调科技风缺少: {label}")
        if re.search(r"transition[^;]*(?:ease-in-out|\blinear\b)|animation[^;]*(?:ease-in-out|\blinear\b)", text, flags=re.IGNORECASE):
            errors.append("暗调科技风禁止 ease-in-out 或 linear 动效曲线")
        if re.search(r"font-family\s*:[^;}\n]*(?:Times New Roman|Georgia|SimSun|Songti|(?<!sans-)serif\b)", text, flags=re.IGNORECASE):
            errors.append("暗调科技风禁止衬线字体")

        for opening, body_html in fragments:
            inline_style = re.search(r'style\s*=\s*["\']([^"\']*)["\']', opening, flags=re.IGNORECASE)
            if inline_style:
                background = re.search(r"background(?:-color)?\s*:\s*([^;]+)", inline_style.group(1), flags=re.IGNORECASE)
                if background and background.group(1).strip().lower() not in {"#000", "#000000", "var(--bg)"}:
                    errors.append("暗调科技风 slide 出现非纯黑内联背景")

        for selector, declarations in re.findall(r"([^{}]+)\{([^{}]*)\}", text, flags=re.DOTALL):
            if ".slide" in selector:
                for value in re.findall(r"background(?:-color)?\s*:\s*([^;]+)", declarations, flags=re.IGNORECASE):
                    clean = value.strip().lower()
                    if clean not in {"#000", "#000000", "var(--bg)"} and not clean.startswith("none"):
                        errors.append(f"暗调科技风 slide CSS 出现非纯黑背景: {clean}")
            if re.search(r"\.table(?:\s+(?:td|th))?", selector):
                if re.search(r"border(?:-top|-left|-right)?\s*:", declarations, flags=re.IGNORECASE):
                    errors.append("暗调科技风表格只允许 border-bottom 行间线")

    if style == "daybreak-launch":
        style_requirements = {
            "杏仁白背景 token": r"--bg\s*:\s*#fff8f1",
            "浓缩咖啡主文字": r"--ink\s*:\s*#2b211b",
            "可读辅助文字": r"--ink-faint\s*:\s*#7d685a",
            "珊瑚强调色": r"--accent-coral\s*:\s*#f05a38",
            "琥珀强调色": r"--accent-amber\s*:\s*#f4a641",
            "135deg 渐变": r"linear-gradient\(135deg",
            "中文主标 800 字重": r"font-weight\s*:\s*800",
            "钉钉进步体字体": r"DingTalk-JinBuTi\.ttf",
            "宣纸纹理强度 token": r"--paper-texture-opacity\s*:\s*0\.78",
            "宣纸纹理素材": r"xuanzhi-paper-texture\.png",
            "宣纸纹理铺满画布": r"background\s*:\s*url\([^)]*xuanzhi-paper-texture\.png[^;]*cover\s+no-repeat",
            "画布内页码定位": r"\.deck-ui\s*\{[^}]*position\s*:\s*absolute",
            "纸上暖色晕染": r"\.paper-bloom\s*\{[^}]*width\s*:\s*58%[^}]*height\s*:\s*116%",
            "偏轴判断结构": r"\.thesis-layout\s*\{[^}]*grid-template-columns",
            "编号式信息行": r"\.editorial-list\s*\{[^}]*border-top",
            "阶梯路径": r"\.step-flow\s*\{[^}]*grid-template-columns\s*:\s*repeat\(4",
        }
        for label, pattern in style_requirements.items():
            if not re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL):
                errors.append(f"暖调宣纸风缺少: {label}")
        if re.search(r"\bsun-orbit\b", text, flags=re.IGNORECASE):
            errors.append("暖调宣纸风禁止旧晨光圆形 sun-orbit")
        if re.search(r"fonts\.(?:googleapis|gstatic)\.com|@import\s+url\(\s*['\"]?https?://", text, flags=re.IGNORECASE):
            errors.append("暖调宣纸风禁止远程字体")
        if re.search(r'class\s*=\s*["\'][^"\']*\bring\b', text, flags=re.IGNORECASE):
            errors.append("暖调宣纸风禁止圆形流程节点")
        if re.search(r"transition[^;]*(?:ease-in-out|\blinear\b)|animation[^;]*(?:ease-in-out|\blinear\b)", text, flags=re.IGNORECASE):
            errors.append("暖调宣纸风禁止 ease-in-out 或 linear 动效曲线")

    if style == "silver-keynote":
        style_requirements = {
            "纯白背景 token": r"--bg\s*:\s*#ffffff",
            "浅银背景 token": r"--bg-alt\s*:\s*#f5f5f7",
            "深墨主文字": r"--ink\s*:\s*#1d1d1f",
            "次级灰文字": r"--ink-2\s*:\s*#86868b",
            "蓝色信号": r"--blue\s*:\s*#0071e3",
            "蓝紫 120deg 渐变": r"linear-gradient\(120deg\s*,\s*#0a84ff[^)]*#5e5ce6",
            "钉钉进步体字体": r"DingTalk-JinBuTi\.ttf",
            "20px 舞台圆角": r"#stage[^{}]*\{[^{}]*border-radius\s*:\s*20px",
            "黑场径向渐变": r"\.slide\.dark[^{}]*\{[^{}]*radial-gradient\(135%\s+115%",
            "顶部进度条": r"id=[\"']progress[\"']",
            "底部章节导航": r"id=[\"']chrome[\"']",
            "统一缓动": r"--ease\s*:\s*cubic-bezier\(\s*\.4\s*,\s*0\s*,\s*\.2\s*,\s*1\s*\)",
        }
        for label, pattern in style_requirements.items():
            if not re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL):
                errors.append(f"苹果极简风缺少: {label}")
        if ".slide.alt" not in text:
            errors.append("苹果极简风缺少: 浅银交替页面")
        if re.search(r"transition[^;]*(?:ease-in-out|\blinear\b)|animation[^;]*(?:ease-in-out|\blinear\b)", text, flags=re.IGNORECASE):
            errors.append("苹果极简风禁止 ease-in-out 或 linear 动效曲线")

    errors.extend(validate_media(text, path))
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="校验 HTML 演示文档的结构、资源和风格基线")
    parser.add_argument("html", type=Path, help="index.html 路径")
    parser.add_argument("--style", default="midnight-launch", choices=["midnight-launch", "daybreak-launch", "silver-keynote"])
    parser.add_argument("--expected-slides", type=int)
    args = parser.parse_args()

    errors, warnings = validate(args.html.resolve(), args.style, args.expected_slides)
    for warning in warnings:
        print(f"WARN: {warning}")
    for error in errors:
        print(f"FAIL: {error}")

    if errors:
        print(f"INVALID errors={len(errors)} warnings={len(warnings)}")
        return 1
    print(f"VALID style={args.style} warnings={len(warnings)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
