---
name: html-deck-studio
description: Create or redesign interactive 16:9 HTML presentations with three selectable visual styles, reusable page templates, and full-deck checks. Use for HTML slides or existing-deck redesign; not ordinary websites or PPTX-only delivery.
---

# HTML 演示工坊

把用户内容做成可双击打开、可翻页的 HTML 演示。

## 入口与读取顺序

1. **先定风格。** 新演示先读 [风格菜单](references/style-registry.md)，主动提供三项选择，按主题推荐一项并等待回答；选定前不创建文件、不写逐页方案。已有明确风格直接采用，修改旧稿沿用原风格。用户自定义时根据其参考形成当前任务简报，不改写 Skill。
2. **只读需要的规则。** 风格确定后，读 [通用制作规范](references/production.md) 和对应的一份风格规范。有图片、多图、视频、图表、表格或引用时，再读 [媒体规范](references/media-evidence.md) 对应章节；不加载另外两套风格。
3. **规划内容。** 根据已有资料确认用途、观众、篇幅与交付位置，只补问会影响制作的缺项。用紧凑逐页表记录“角色、核心判断、版式、素材”，每页一个判断。改旧稿默认保留事实、含义和顺序，重写或重排需用户授权。
4. **取模板制作。** 用下面的目录和页面提取功能选择起点，替换为用户内容；按主题改稿、补充版式。模板内的概念提案、样品与演示数据必须替换或明确保留其属性。
5. **检查交付。** 运行成品检查，再在浏览器逐页查看与操作。报告风格、文件位置、页数、检查范围和资源回退；未实际完成的视觉验收如实说明。

## 模板入口

命令中的脚本路径相对本 Skill。`--kind story` 为基础叙事，`--kind media` 为媒体页面；两类都在统一模板目录中，保留所选风格的完整样式与交互。

```bash
# 只看页面目录，不读取整份 HTML
python3 scripts/scaffold_deck.py --style <style-id> --list
# 按需查看页面内容，保留原编号便于定位
python3 scripts/scaffold_deck.py --style <style-id> --kind media --pages 3,12-13 --inspect
# 仅创建需要的页；省略 --pages 则复制该类全部页面
python3 scripts/scaffold_deck.py --style <style-id> --kind media --pages 3,12-13 --output /absolute/output
python3 scripts/validate_deck.py /absolute/output/index.html --style <style-id>
```

提取时会带上页内引用所需的关联页、重新编号，并复制实际用到的本地资源。输出目录已有内容时停止；得到覆盖授权后才用 `--force`。素材和 HTML 必须一起交付。

## 控制阅读量

先看目录，再读选中页面；默认不读完整模板、脚本源文件、其他风格或开发资料。CSS 与交互已在模板内，通常直接保留；只有修改具体构图或功能时，才定位读取对应部分。混用页面时沿用一套控制器并验证交互，不叠加两套翻页逻辑。续改时只重读相关规则与受影响页面；上下文已不足以可靠执行时再补读。

不为省字跳过原始内容、必要来源核对和全稿验收。未获联网或下载授权时，使用随包或用户已有素材，不新增远程字体、图片、框架或依赖。
