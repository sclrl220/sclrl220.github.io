---
categories:
  - "[[_Posts]]"
author:
  - "[[sclrl220]]"
url: https://sclrl220.github.io/posts/obsidian-slashplus-plugin/
created: 2026-12-29
published: 2026-12-29
topics:
  - Obsidian
tags:
  - status/published
title: Obsidian斜杠命令增强-SlashPlus插件
description: 一条斜杠唤出 Obsidian 的写作格式、提示块、图标联想与表情搜索。
---
> 从一条斜杠开始，让想法自然成形。

你大概有过这样的时刻：写笔记时想插一个提示块，却记不清是 `> [!note]` 还是 `> [!info]`；想画流程图，又得翻 Mermaid 的语法文档；想执行一个命令，命令面板里却全是记不住的英文名字。

SlashPlus 想用最简单的方式解决这个问题：**敲一条斜杠，把能做的事都摆在你面前。**

今天，SlashPlus 0.1.0 在 GitHub 正式发布。这篇文章带你过一遍它的功能，也聊聊背后的工程取舍。文中截图来自 Windows 桌面端的临时演示笔记。

## 它从哪里来

SlashPlus 基于 [JeffShanCha](https://github.com/JeffShanCha) 以 MIT 许可证开源的 Obsidian 插件 [InkSlash](https://github.com/JeffShanCha/inkslash) 修改而来。感谢原作者开源了这么好的底座——上游版权声明已完整保留在 `LICENSE` 中。

在此基础上，我做了一系列增强与重构：中英文双语界面、`:car` 图标输入联想、数据懒加载、逐项功能开关与菜单排序……并以 0.1.0 作为独立项目的起点重新编号。

- 仓库：[SlashPlus](https://github.com/sclrl220/SlashPlus)
- 下载：[SlashPlus下载](https://github.com/sclrl220/SlashPlus/releases/latest)

## 一条斜杠能做什么

在任意可编辑笔记的行首或空格后输入 `/`（也支持 `／`、`、`、`\`），菜单应声而出：

![斜杠菜单：最近使用与命令入口](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847373.png)
*空斜杠菜单：上方是置顶与最近使用的命令，下方是「全部命令」入口。*

记不清功能在哪？直接搜。`/流程图`、`/属性`、`/callout`、`/heading`，中英文关键词都认，模糊匹配也能用——`/scf` 就能找到「保存当前文件」。子菜单里的具体条目会被搜索直接列出，不用一层层点进去。方向键选择，回车插入或执行，Esc 或空格退出。

「全部命令」面板可以搜索并执行 Obsidian 与所有已启用插件的命令，显示命令来源和已有快捷键，支持图钉置顶。所以如果你在截图里看到 Copilot 之类其他插件的命令，那是正常的——SlashPlus 只负责列出并调用它们，不改动对应插件。

## 写作与格式，伸手就来

「基础」分类收纳了一至六级标题、有序与无序列表、任务、表格、引用、分隔线、链接、代码块和块公式；「文本格式」子菜单则是加粗、斜体、下划线、删除线、高亮、行内代码、行内公式、隐藏注释与标签。

![基础写作分类与文本格式子菜单](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847375.png)
*基础写作分类展开，文本格式子菜单在浏览列表中标有「子菜单 ›」。*

要让命令处理已有文字，先选中正文，再从命令面板运行「SlashPlus: 打开中文插入菜单（支持选中文本）」，可以为它绑一个顺手的快捷键。

## 提示块：搜索直达，图标任选

输入 `/callout` 或 `/提示块`，常用分类的「提示块」、模板与内容里的「折叠提示块」，连同 Obsidian 原生的「插入提示块」命令会一起出现在结果里——插入项和原生命令不再二选一。

![搜索 callout 同时命中插入项与原生命令](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847376.png)
*一次搜索，三种入口。*

选中提示块后，图标选择器随窗口宽度自适应排列，内容多时只需上下滚动。可以挑常用图标，也可以输入 `lightbulb` 这样的图标 ID 实时预览。

![自适应宽度的提示块图标选择器](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847377.png)
*提示块图标选择器：常用图标网格 + Lucide 图标 ID 输入。*

以前保存的自定义 SVG 图标依然能显示：静态形状、渐变与内部引用保留，脚本、事件和外部资源会被清洗掉。即使哪天停用了 SlashPlus，笔记内容仍然可读。

## 主打新功能：输入 `:car`，图标自己浮出来

这是 0.1.0 我最喜欢的新能力。在普通正文的行尾输入冒号加名称，比如 `:car`，一个 Lucide 图标联想列表就会弹出来：

![输入 :car 弹出的 Lucide 图标联想列表](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847378.png)
*每行显示图标预览、`:名称:` 短代码和所属 Lucide 分类，回车即插入。*

排序按匹配质量分级：名称完全一致 > 整词前缀 > 普通前缀 > 词首匹配 > 子串包含 > 子序列匹配，最多显示 10 条。上下方向键挑选，回车插入短代码，光标停在闭合冒号之后。

它也很克制，懂得什么时候不该出现：

- YAML 属性区、围栏代码块、行内代码、行内公式和 `$$` 公式块里不弹；
- 冒号前紧跟数字、下划线、斜杠或冒号时不触发——`12:30`、文件路径、`https://` 都不会被误伤；
- 默认开启，也可以在「设置 → SlashPlus → 输入时联想 Lucide 图标」里关掉。

插入的 `:图标名:` 短代码会在阅读视图与实时预览中渲染成真正的图标。代码、链接、属性区里的短代码不会被替换；停用插件后，短代码仍以普通文本可读，笔记不会变成乱码。

## 两个搜索器：1,858 个表情与 2,537 个图标

联想适合「我知道名字」的场景；想慢慢逛，就用搜索器。「高级 → 表情」子菜单有两个入口，输入 `/表情` 直达：

![搜索表情找到子菜单与两个搜索器](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847379.png)
*Emojiall 表情与 Lucide 图标，一个子菜单收纳。*

**Emoji 搜索器**收录 Emojiall 全部 1,858 个表情，带中文名称与短代码，11 个分类筛选（笑脸、手势、人物、动物、自然、食物、出行、物品、活动、符号、旗帜），实时结果计数，卡片网格回车即插。结果最多显示前 300 个，底部会提示你继续输入缩小范围。

![Emoji 搜索器的分类筛选与卡片网格](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847380.png)
*分类 chips、结果计数与表情卡片。*

**Lucide 搜索器**收录全部 2,537 个图标和官网 45 个官方分类，分类标签分两行横向滚动，可与搜索组合。更好玩的是样式自定义器：颜色、描边宽度（0.5–4 px）、尺寸（12–48）都能调，卡片实时预览。

![Lucide 图标搜索器的官方分类与样式自定义器](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847381.png)
*自定义器默认折叠为一行，展开后是三行对齐的滑杆与色板。*

非默认样式会编码进短代码，例如 `:phone-call|e03131|3|30:`——十六进制颜色不带 `#`，这样 Markdown 永远不会把它误认成标签。全部保持默认时，插入的就是干净的 `:图标名:`。

## 给文字一点颜色

选中单行普通文字，「文字颜色 / 字号」工具栏自动浮出：十二色相环的 12 种色相、自定义 `#RRGGBB`，还有一个收录 210 种常用颜色的下拉框（按中文名、英文名或 HEX 搜索）；字号从 12 到 70 共 15 档，外加「默认」。

![文字颜色与字号弹窗](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847382.png)
*色相、自定义 HEX、字号网格与实时预览，确认后点「应用」。*

格式以行内 HTML `span` 保存，停用插件后阅读模式依然显示；重新完整选中已设样式的文字可以继续调整，不会重复嵌套标签；「恢复默认颜色与字号」一键还原。为保护笔记，代码、属性、链接、多行选区和含 Markdown 标记的选区一律不处理——取消操作也绝不改动原文。

## 表格与图表，一句话的事

输入 `/多维表格`，Bases 表格与列表视图直接列出，菜单右侧标明所需的核心插件。Bases 的每一行是一篇笔记，新建视图默认筛选当前目录及其子目录的 Markdown 文件。

![搜索多维表格找到 Bases 表格与列表视图](https://gitee.com/Tyme/cloudpic/raw/master/obs/20261229180847383.png)
*Bases 视图入口，依赖标注一目了然。*

Mermaid 流程图、思维导图、甘特图、UML 类图／时序图／状态图、饼图、柱状图、折线图、时间线、实体关系图——11 种图表模板即插即用。Canvas、Tasks、Dataview、Meta Bind、Maps、Templater、Tracker、Excalidraw、Kanban 等插件也都有对应入口，菜单会标明缺少的依赖和版本要求，但绝不会替你自动安装任何东西。

## 工程细节：250 KB 的秘诀

功能越加越多，体积却反而小了。早期版本把 2,537 个 Lucide 图标和 1,858 个表情的全量数据内嵌在 `main.js` 里，启动就要解析约 1.1 MB 的代码。0.1.0 把数据外置成两个 gzip 文件：

| 文件 | 体积 | 加载时机 |
| --- | --- | --- |
| `main.js` | 约 250 KB | 插件启用 |
| `lucide-data.json.gz` | 约 129 KB | 首次触发图标联想／打开 Lucide 搜索器／渲染图标短代码 |
| `emoji-data.json.gz` | 约 27 KB | 首次打开 Emoji 搜索器 |

数据通过浏览器原生 `DecompressionStream` 按需解压，普通 Markdown 编辑完全不碰它们。笔记里已有短代码而数据还没到？阅读视图会等数据到达后补渲染，实时预览自动刷新。

还有几条底线：

- **零网络、零遥测、零广告**：不需要账号、API Key 或付费，所有数据留在本地 `data.json` 与你的仓库里；
- **109 项回归测试**：重点保护「旧笔记不被改写」和「自定义 SVG 不执行脚本」这两件最容易出事的地方；
- **逐项功能开关与拖拽排序**：菜单里每个选项都能单独关掉，顺序随你拖，改动即时生效；
- **双语界面**：默认跟随 Obsidian 语言，搜索始终兼容中英文关键词。

## 安装：五个文件，缺一不可

目前 SlashPlus 以 GitHub Release 方式分发（尚未上架社区目录），手动安装很简单：

1. 在 [最新版本](https://github.com/sclrl220/SlashPlus/releases/latest) 下载 `main.js`、`manifest.json`、`styles.css`、`lucide-data.json.gz`、`emoji-data.json.gz`；
2. 放进 `<你的仓库>/.obsidian/plugins/slash-plus/`；
3. 重新加载 Obsidian，在「设置 → 第三方插件」中启用 **SlashPlus**。

两个 `.gz` 是图标联想、搜索器与内联渲染的必需数据，必须和 `main.js` 同目录。升级时只替换这五个文件，`data.json` 里的设置、自定义图标、置顶与历史记录原样保留。最低版本要求 Obsidian 1.13.7；允许移动端安装，但尚未真机验证。

## 致谢与许可

再次感谢 [JeffShanCha](https://github.com/JeffShanCha) 开源的 [InkSlash](https://github.com/JeffShanCha/inkslash)——没有这个底座，就没有 SlashPlus。上游版权声明已保留在 `LICENSE`，项目同样以 MIT 许可证发布。

SlashPlus 与 Obsidian 及接入的第三方插件均为独立项目。如果你在使用中遇到问题或有新想法，欢迎到 [Issues](https://github.com/sclrl220/SlashPlus/issues) 聊聊。

**从一条斜杠开始，让想法自然成形。**
