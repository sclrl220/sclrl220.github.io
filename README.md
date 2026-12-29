# <img src="site/favicon.png" alt="" width="30" height="30"> 半页

一个安静的个人博客——没有喧闹，没有噱头，只写值得落笔的东西。

线上地址：<https://sclrl220.github.io>

## 架构

纯静态站点，零第三方依赖。

```
Obsidian 库写笔记
      │  Copilot Chat 里打 /publish
      ▼
skill 校验 front matter → 复制到 posts/ → git push
      ▼
GitHub Actions 跑 build.py（Python 标准库）
      ▼
产物上传为 Pages artifact → 部署
```

- **构建产物不入库**，仓库只存源文件，git 历史干净
- workflow 只有 `contents: read`，**无写权限**，不会回推
- 不发布就是草稿 —— 不调 skill，笔记永远留在库里

## 目录

| 路径 | 说明 |
|---|---|
| `posts/` | 文章源文件（Markdown）与 `images/` 配图 |
| `site/layout.html` | 页面外壳，`{{TOKEN}}` 占位符 |
| `site/index.html` | 首页，只展示最新一篇 |
| `site/writing.html` | 文章列表，日期 + 标题两列 |
| `site/topic.html` | 主题聚合页（单主题） |
| `site/topics.html` | 主题索引页，列出全部主题与计数 |
| `site/post.html` | 文章页 |
| `site/about.html` | 关于页，手写内容 |
| `site/404.html` | 错误页 |
| `site/style.css` | Flexoki 配色 + 排版，明暗双套 |
| `site/favicon.png` | 站点图标：浏览器标签页、页眉站名前的小图标、apple-touch-icon |
| `build.py` | 生成器，Python 3.8+ 标准库 |
| `.github/workflows/deploy.yml` | 构建并部署到 GitHub Pages |

## 写一篇文章

1. 在 Obsidian 库里用 `Templates/Post Template.md` 新建笔记，文件名默认即标题（front matter 有 `title` 时以它为准）。
2. 写完后在 Copilot Chat 里打 `/publish`。
3. skill 会：生成英文 slug → 让你确认 → 写 `url` / `published` / `tags: status/published` → 搬运配图 → 复制到 `posts/` → 提交推送。
4. Actions 自动构建，约 1-2 分钟后上线。

### front matter

```yaml
---
title: 我的文章标题      # 缺省取文件名（不含 .md）
description: 一句话摘要   # 缺省取正文首段
url: https://sclrl220.github.io/posts/my-post/
created: 2026-12-29
published: 2026-12-29   # 空 = 草稿，skill 拒绝发布
topics: [随笔, 工具]
tags:
  - status/published    # 必须含此标签才会被构建
---
```

- **`tags` + `published`**：`tags` 必须含 `status/published`，且 `published` 是 `YYYY-MM-DD` 日期，两条同时满足才会被构建，否则按草稿跳过。
- **`slug`** 依次取 `slug` 字段 → `url` 末段 → 标题。只能用小写字母、数字、连字符，且必须唯一。
- **`published`** 首次发布时由 skill 填当天日期；已存在则保留原值。
- **`topics`** 生成 `/topics/<主题>/` 聚合页。
- 其余字段（`categories`、`author`、`created` 等）只保留在源文件里，不参与页面渲染。

## 正文支持的语法

标题、段落、粗体、斜体、删除线、行内代码、围栏代码块、引用、有序 / 无序 / 任务列表（含嵌套）、表格、链接、图片、分割线。

Obsidian 扩展：

| 语法 | 行为 |
|---|---|
| `[[另一篇]]` | 目标已发布 → 站内链接；未发布 → 纯文本（不留死链） |
| `[[另一篇\|别名]]` | 同上，显示别名 |
| `![[图.png]]` | 从 `posts/images/` 取图 |
| `> [!note] 标题` | callout，8 种配色 |

**不支持**：数学公式、语法高亮、脚注、原始 HTML（会被转义）。

外链图片（`![alt](https://...)`）原样保留，不搬运。

## 本地构建

```bash
python3 build.py
```

产物输出到 `public/`（已在 `.gitignore` 中）。零依赖，不需要 `pip install`。

## 配色

[Flexoki](https://stephango.com/flexoki)，由 Steph Ango 设计，MIT 授权。按 `D` 键或点页头按钮切换明暗主题。

## 致谢

设计参考 [stephango.com](https://stephango.com)。
