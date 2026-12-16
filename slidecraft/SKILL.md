---
name: slidecraft
description: 把讲稿、提纲、文字、图片和数据做成纸白 16:9 本地 HTML 演示。按讲述目的分页、提炼重点和选版，改稿时保留已定构图。
---

# SlideCraft

1. **先读完整篇。** 确认听众要弄懂什么、最后能做什么。按原稿顺序把每一段的作用想清楚。遇到没有分页的讲稿，先按[从讲稿到页面](references/selection.md)整理成提纲。用户已定页序、版式或原文时优先遵守。
2. **再定每一页。** 围绕听众的一个问题选定视觉焦点。讲解时把结论和证据、操作和截图、对比双方放在一起。需要听众先想一想时，把答案留到下一页。保留事实、原话、数字、单位、出处和限制条件。用[场景与版式](assets/场景版式.json)和[样页填写指南](references/样页填充指南.md)选构图。讲清原件上的句子、同一图的调整或两段声音的差异时，按[输入与选版](references/selection.md)选原件细读、同图对照或声音对听。改稿沿用能讲清内容的样式，空间不足先续页，关系变化再换版。
3. **先看页序再出稿。** 用 `--outline` 看标题、版式和重点。只读各页标题，能否顺着听懂整件事？检查重复、跳步和过密。编号步骤、条件分支、反馈闭环和横排要点上方只放一个居中短标题，省去标点和小字。收尾用一句话写出结论或动作。视频封面和放映保留原片比例。两段或三段 16:9 横片同页并排，9:16 竖片无论单片或多片，默认配细边手机框。
4. **验收。** 对照[样页图集](references/visual-index.md)和[设计规范](references/design.md)核对断行、图文、读数与视觉焦点。正式封面参照语义关键词卡，标题左侧用贴题小图，标题正下用手写英文题签。其他手写字段按样图写短英文，中文说明放对应内容位。按[生成与检查](references/production.md)实播，核对翻页和页内操作，交付可一起移动的 `index.html`、`brief.json` 和 `assets/`。

数值图表按讲述目的选 `图形`。看两期差值用「前后对照」，可配英文手写尾题。「百格占比」标题与左栏大数字左对齐。「分组走势」和「构成对比」用居中单标题。后三种省去题签和副题。

制作样册时，每处文字说明这个位置填什么，手写位用简短英文标明用途。制作正式演示时，逐处换成本次材料中的内容，包含题签、图注和切换后显示的文字。

在本 Skill 目录执行。

~~~sh
python3 -B scripts/build_deck.py --list
python3 -B scripts/build_deck.py --inspect chapter-break
python3 -B scripts/build_deck.py --outline /absolute/path/outline.md --output /absolute/path/deck
python3 -B scripts/build_deck.py --brief /absolute/path/brief.json --output /absolute/path/deck
python3 -B scripts/build_deck.py --check /absolute/path/deck
node scripts/check_layout.cjs /absolute/path/deck
~~~

试选版时省去 `--output`，只看页序和版式，不复制素材。可用[试用清单](examples/brief.json)生成两页预览。
