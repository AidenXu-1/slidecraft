# HTML Deck Studio

把内容做成可双击打开、可翻页、可交付的 16:9 HTML 演示。内置三套视觉风格、80 页可复用模板，以及选页生成和成品检查工具。

> 适用于 Codex 等支持 Agent Skills 的 AI 工具。它生成可离线打开的 HTML 演示，不是 PPTX 模板包。

## 它能做什么

- 从内容规划到完整 HTML 演示。
- 支持图片、多图、视频、图表、表格和引用。
- 从模板中只取需要的页面，自动带上关联资源并重新编号。
- 检查页面结构、本地资源、风格标记和媒体回退。
- 按需读取规则，制作一套风格时不加载另外两套。

## 三套风格

| 风格 | ID | 适合的内容 |
| --- | --- | --- |
| 暗调科技风 | `midnight-launch` | AI、科技产品、发布会、数据叙事 |
| 暖调宣纸风 | `daybreak-launch` | 人文、教育、品牌故事、中式美学 |
| 苹果极简风 | `silver-keynote` | 产品介绍、商业演示、极简发布会 |

## 安装

1. 在 [Releases](https://github.com/AidenXu-1/html-deck-studio/releases/latest) 下载作者上传的 `html-deck-studio-v1.0.0.zip`。
2. 解压后保留完整的 `html-deck-studio` 文件夹。
3. 把该文件夹放入你的 Agent Skills 目录。Codex 默认位置为 `~/.codex/skills/`。
4. 新建一个任务，请 AI 使用 `html-deck-studio` 制作演示。

请下载 Release 中的专用 ZIP，不要使用 GitHub 自动生成的 `Source code` 压缩包。

## 怎么使用

直接告诉 AI 你的主题、观众和用途。新演示会先让你选择风格，确认后再规划和制作。

```text
选风格 → 规划每页的一个核心判断 → 取需要的模板页
       → 替换内容和素材 → 检查文件 → 在浏览器逐页验收
```

示例请求：

```text
使用 html-deck-studio，把这份产品介绍做成 12 页中文 HTML 演示。
观众是初次了解产品的客户，用于 15 分钟现场讲解。
```

## 页面模板工具

以下命令在本 Skill 目录内运行。

```bash
# 只看某套风格的页面目录
python3 scripts/scaffold_deck.py --style midnight-launch --list

# 查看指定媒体页
python3 scripts/scaffold_deck.py --style midnight-launch --kind media --pages 3,12-13 --inspect

# 生成指定页面
python3 scripts/scaffold_deck.py --style midnight-launch --kind media --pages 3,12-13 --output /absolute/output

# 检查成品
python3 scripts/validate_deck.py /absolute/output/index.html --style midnight-launch
```

## 包里有什么

```text
html-deck-studio/
├── SKILL.md              使用入口和工作顺序
├── agents/               显示名称与简介
├── references/           通用规范、媒体规范和三套风格
├── assets/templates/     六份 HTML 模板，共 80 页
├── assets/media/         模板使用的本地素材
├── assets/fonts/         本地字体
├── assets/textures/      风格纹理
└── scripts/              查看、生成和检查工具
```

Release 安装包保留 38 个运行文件，不包含本地开发记录、测试过程和备份。

## 使用边界

- 模板里的提案文字、演示数据和样例素材需要替换，不应当成用户事实。
- 自动检查能发现结构和资源问题，无法代替人在浏览器里逐页看效果。
- 替换长文、数据或素材后，需要重新检查溢出、引用、字体和媒体播放。
- 当前输出为 HTML 文件夹，不保证直接转换成 PPTX 后保留全部效果。

## 当前版本

`v1.0.0` 是首个公开版。安装包在独立临时目录中通过 12 种完整或选页生成检查，包内 38 个文件与当前运行版逐一匹配。

SHA-256：

```text
4e1da69859d99e6d0f70a5874b84edee1914089215086be7b724a90750d8429d
```

## 许可证

[MIT License](LICENSE) © 2026 AidenXu-1
