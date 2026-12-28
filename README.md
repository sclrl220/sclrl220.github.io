# 半页 · sclrl220.github.io

一个安静的个人博客——没有喧闹，没有噱头，只写值得落笔的东西。

线上地址：<https://sclrl220.github.io>

## 技术

纯静态 HTML / CSS / JS，配一个 Python 构建脚本（唯一依赖 `markdown`），托管于 GitHub Pages。推送到 `master` 后，Actions 工作流 `Rebuild site from blog/` 自动重建索引。

## 目录

| 路径 | 说明 |
|---|---|
| `blog/` | 文章（Markdown 或 HTML）与 `images/` 配图 |
| `p/about.html` | About 页 |
| `index.html` | 首页（手工版式 + 生成区块） |
| `archives/` | 归档页（自动生成） |
| `atom.xml` / `sitemap.xml` | RSS 与站点地图（自动生成） |
| `css/` `js/` `fancybox/` | 样式、脚本与图片灯箱 |
| `build.py` | 构建脚本 |
| `.github/workflows/build-site.yml` | 自动重建工作流 |

## 写一篇文章

1. 新建 `blog/<slug>.md`，带 YAML front matter：

   ```yaml
   ---
   title: 标题
   date: YYYY-MM-DD
   description: 摘要
   teaser: 可选，首页/归档短摘要（优先于 description）
   ---
   ```

2. 图片放 `blog/images/`，正文用相对路径 `images/xxx.png` 引用；首张图自动作为展示图。
3. 推送到 `master`，Actions 自动渲染文章页并更新首页、归档、RSS、站点地图。

本地构建：

```bash
pip install -r requirements.txt
python build.py
```

## 约定

- `<!-- BEGIN:GENERATED:xxx -->` 包裹的区块会被构建覆盖，其余手工文案与版式保持不变。
- 已有 HTML 文章按原样参与索引（解析 `post-title`、`time`、`description`）。
- 提交信息含 `[skip ci]` 可跳过自动重建。

## 致谢

设计源自 [WBB](https://wbb.beauty)，内容风格参考 I Just Wanna Blog。