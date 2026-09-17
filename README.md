<h1 align="center">HTML Deck Studio</h1>

<p align="center"><strong>把你的内容，做成能直接演示的 HTML。</strong></p>

<p align="center">三套视觉风格 · 80 页可复用模板 · 16:9 演示</p>

<p align="center">
  <a href="https://github.com/AidenXu-1/html-deck-studio/releases/latest"><strong>下载 Skill</strong></a>　·　
  <a href="#开始使用">开始使用</a>　·　
  <a href="#进阶工具">进阶工具</a>
</p>

## 三套风格模板

<table>
<tr>
  <th align="center" width="33%">暗调科技风</th>
  <th align="center" width="33%">暖调宣纸风</th>
  <th align="center" width="33%">苹果极简风</th>
</tr>
<tr>
  <td align="center"><a href="docs/readme/midnight-content.png"><img src="docs/readme/midnight-content.png" alt="暗调科技风内容页：概念工作台主图与两处局部细节组合排版" width="280"></a></td>
  <td align="center"><a href="docs/readme/daybreak-content.png"><img src="docs/readme/daybreak-content.png" alt="暖调宣纸风内容页：观察、收集、比较三张图片呈阶梯式排列" width="280"></a></td>
  <td align="center"><a href="docs/readme/silver-content.png"><img src="docs/readme/silver-content.png" alt="苹果极简风内容页：横向条形图配数据解读，使用模板演示数据" width="280"></a></td>
</tr>
<tr>
  <td align="center">产品发布 · 科技主题</td>
  <td align="center">品牌故事 · 人文分享</td>
  <td align="center">课程讲解 · 商业分析</td>
</tr>
</table>

## 从内容到演示

把主题、文稿和已有素材交给 AI，先选风格，再规划每页内容，完成可在浏览器中翻页的演示。

| 你提供 | 你得到 |
| --- | --- |
| 主题或文稿、观众与用途；有图片、视频或数据时一起提供 | 一个完整演示文件夹，包含 `index.html` 和所需素材，可离线打开，也可继续修改 |

- **内容各有位置**：标题、图片、多图、视频、图表、表格与引用，都有可复用版式。
- **只取需要的页面**：按页选取模板，带上关联资源并重新编号。
- **交付前检查**：检查结构和资源，再在浏览器逐页查看画面与翻页效果。

## 开始使用

适用于支持 Agent Skills、能够读写本地文件和执行命令的 AI 工具。内置脚本需要 Python 3。

### 1. 安装 Skill

从 [最新发布页](https://github.com/AidenXu-1/html-deck-studio/releases/latest) 下载 **`html-deck-studio-v1.0.0.zip`**，解压后把完整的 `html-deck-studio` 文件夹放入你的 Agent Skills 目录。

Codex 默认目录为 `~/.codex/skills/`，安装后的入口应为：

```text
~/.codex/skills/html-deck-studio/SKILL.md
```

### 2. 提供内容与用途

新建一个任务，附上材料，再告诉 AI：

```text
使用 html-deck-studio，
把附件的产品介绍做成 12 页中文演示。
观众：初次了解产品的客户。
用途：15 分钟现场讲解。
请先让我选择风格，完成后交付 HTML。
保存到当前项目的 presentation 文件夹。
```

### 3. 选风格，查看成品

AI 会先让你选择风格，确认后规划与制作。已经明确指定风格时直接采用；修改旧稿默认沿用原风格。

完成后，双击交付文件夹中的 `index.html`，用 **← / → / 空格**翻页。检查文字、图片和视频后，把整个文件夹一起交付。

> 当前交付格式为 HTML 演示文件夹。若需要 PPTX，不保证转换后保留全部效果。

## 进阶工具

<details>
<summary>查看页面目录、选页生成与检查命令</summary>

以下命令在 Skill 文件夹中运行。三套风格 ID 分别为 `midnight-launch`、`daybreak-launch`、`silver-keynote`。

```bash
# 查看页面目录
python3 scripts/scaffold_deck.py --style midnight-launch --list

# 查看指定媒体页的内容
python3 scripts/scaffold_deck.py --style midnight-launch --kind media --pages 3,12-13 --inspect

# 生成选中的页面，替换为你的实际输出路径
python3 scripts/scaffold_deck.py --style midnight-launch --kind media --pages 3,12-13 --output /absolute/output

# 检查演示文件
python3 scripts/validate_deck.py /absolute/output/index.html --style midnight-launch
```

`--kind story` 选择基础叙事页，`--kind media` 选择媒体页。输出文件夹已有内容时，工具会停止，避免意外覆盖。

</details>

[风格选择说明](references/style-registry.md) · [制作与验收规范](references/production.md) · [媒体与引用规范](references/media-evidence.md) · [问题反馈](https://github.com/AidenXu-1/html-deck-studio/issues)

[MIT License](LICENSE) © 2026 AidenXu-1
