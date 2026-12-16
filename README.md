<h1 align="center">SlideCraft</h1>
<p align="center"><strong>把讲稿、图片和数据排成一份可以离线播放的演示。</strong></p>
<p align="center">
  <a href="https://github.com/AidenXu-1/html-deck-studio/releases/latest"><strong>下载 SlideCraft</strong></a>　·　
  <a href="#看一眼效果">看效果</a>　·　
  <a href="#开始使用">安装与上手</a>
</p>

<picture>
  <source media="(max-width: 640px)" srcset="docs/slidecraft-preview-mobile.jpg">
  <img src="docs/slidecraft-preview.jpg" width="1200" alt="SlideCraft 的纸白演示样页，包括封面、界面讲解、两期指标对比和双横屏视频">
</picture>

从观众要理解的问题出发，先定页序，再按内容选版。SlideCraft 内置纸白与纯白背景，覆盖 **12 个讲述场景、16 类版式、46 张语义样页**。生成后直接在浏览器里翻页、播放片段或切换对照。

## 看一眼效果

| 内容 | 排法 |
| --- | --- |
| 课程、提案与现场分享 | 用宋体章节页、语义封面和要点清单串起讲述顺序 |
| 数字、流程与条件 | 查原值用表格，看差值和趋势用图表，按条件走用分支图 |
| 图片、界面与原件 | 贴着原图讲关键位置，点开局部、拖动查看前后差异 |
| 视频与声音 | 横片 16:9 并排，竖片 9:16 配细边手机框，两段音频可交替试听 |

[浏览 46 张样图](slidecraft/references/visual-index.md) · [查看设计规范](slidecraft/references/design.md) · [查看版式与动效](slidecraft/references/layouts.md)

## 开始使用

1. 从 [发布页](https://github.com/AidenXu-1/html-deck-studio/releases/latest) 下载 `slidecraft-v2.0.0.zip`。解压后，将完整的 `slidecraft` 文件夹放到支持 Agent Skills 的工具所读取的 Skill 目录。Codex 可放在项目中的 `.agents/skills/`，或用户目录的 `~/.agents/skills/`。
2. 新开一个任务，附上讲稿及素材，告诉 AI 观众是谁、准备讲多久、哪些原话或数据必须保留。例如：

   > 用 $slidecraft 把附件整理成 8 页中文演示，给第一次接触这门课的人看。保留引语和出处，先给我看页序，再生成可以离线放映的成品。

3. 双击成品目录的 `index.html`。用方向键或空格翻页，按 **F** 全屏。将 `index.html`、`brief.json` 和 `assets/` 一起移动或分享。

生成只需要 **Python 3.9 或更新版**。用 Chrome 打开演示可播放离线素材。自动检查排版另需 Node.js、Playwright 和本机 Chrome。发布前在 macOS 实测。成品格式为 **16:9 HTML 演示文件夹**。

<details>
<summary>在终端生成第一份演示</summary>

在解压后的 `slidecraft` 文件夹运行。输出目录需尚未创建。

```bash
python3 -B scripts/build_deck.py --brief examples/brief.json --output ../slidecraft-demo
python3 -B scripts/build_deck.py --check ../slidecraft-demo
```

其中 `--check` 用保存的清单核对成品能否重做。交付前再对照原稿核查引语、数字、出处和页尾提醒。更详细的命令见[生成与检查](slidecraft/references/production.md)。

</details>

## 沿革与许可

SlideCraft v2.0.0 接续 HTML Deck Studio，项目于 **2026 年 9 月 16 日**首次发布。需要继续维护旧三套风格或使用旧脚本，可从 [v1.0.0](https://github.com/AidenXu-1/html-deck-studio/releases/tag/v1.0.0) 取原安装包。使用新版时请在对话中调用 `$slidecraft`。

源代码采用 [MIT 许可](LICENSE)。随包字体采用 SIL Open Font License 1.1，许可文本随字体保存。[字体与样页素材说明](docs/credits.md) · [提交反馈](https://github.com/AidenXu-1/html-deck-studio/issues)
