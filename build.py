#!/usr/bin/env python3
"""从 blog/*.md 与 blog/*.html 生成文章页、首页、归档、Atom RSS 与 Sitemap。

用法：python build.py（依赖见 requirements.txt）
Markdown 文章放 blog/<slug>.md，支持 YAML front matter（title/date/description/teaser），
构建时自动渲染为 blog/<slug>.html；图片放 blog/images/，正文写相对路径 images/xxx.png。
已有 blog/*.html 文章保持原样，同样参与索引生成。

HTML 文章可解析字段：
  <h1 class="post-title">标题</h1>
  <time datetime="YYYY-MM-DD">日期</time>
  <meta name="description" content="摘要">
  <meta name="teaser" content="可选：首页/归档短摘要（优先于 description）">
  正文 .post-body 中的第一张 <img> 自动作为文章展示图。

页面中由 <!-- BEGIN:GENERATED:xxx --> / <!-- END:GENERATED:xxx --> 包裹的
区块会被本脚本替换，其余手工文案与版式保持不变。
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BLOG_DIR = ROOT / "blog"
ARCHIVES_DIR = ROOT / "archives"
SITE = "https://sclrl220.github.io"
SITE_NAME = "半页"
AUTHOR = "sclrl220"


@dataclass
class Post:
    title: str
    date: str          # YYYY-MM-DD
    iso_date: str      # ISO 8601 UTC, for Atom
    slug: str
    url: str           # /blog/<slug>.html
    description: str
    teaser: str
    image: str | None  # 相对站点根，如 blog/images/slash-menu.png

    @property
    def summary(self) -> str:
        return truncate(self.teaser or self.description, 120)


def read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path: Path, content: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def truncate(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rstrip() + "…"


def iso_utc(raw: str) -> str:
    raw = raw.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return raw + "T00:00:00Z"
    if raw.endswith("Z"):
        return raw
    try:
        from datetime import datetime, timezone
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return raw


def parse_post(path: Path) -> Post | None:
    text = read_text(path)

    title_m = re.search(r'<h1 class="post-title">(.*?)</h1>', text, re.S)
    if not title_m:
        title_fallback = re.search(r"<title>(.*?)</title>", text, re.S)
        if not title_fallback:
            print(f"[skip] 找不到标题: {path.name}")
            return None
        title = re.sub(r"\s*\|\s*" + re.escape(SITE_NAME) + r"\s*$", "", title_fallback.group(1)).strip()
    else:
        title = html.unescape(re.sub(r"<[^>]+>", "", title_m.group(1))).strip()

    time_m = re.search(r'<time[^>]*\bdatetime="([^"]+)"', text)
    if not time_m:
        print(f"[skip] 找不到日期: {path.name}")
        return None
    raw_date = time_m.group(1).strip()
    date = raw_date[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        print(f"[skip] 日期格式异常: {path.name} ({raw_date})")
        return None

    desc_m = re.search(r'<meta name="description" content="([^"]*)"', text)
    teaser_m = re.search(r'<meta name="teaser" content="([^"]*)"', text)
    description = html.unescape(desc_m.group(1)).strip() if desc_m else ""
    teaser = html.unescape(teaser_m.group(1)).strip() if teaser_m else ""

    body_start = text.find('<div class="post-body">')
    image: str | None = None
    if body_start != -1:
        img_m = re.search(r'<img\b[^>]*\bsrc="([^"]+)"', text[body_start:])
        if img_m:
            src = img_m.group(1).strip()
            if src.startswith(("http://", "https://", "data:")):
                image = src
            elif src.startswith("/"):
                image = src.lstrip("/")
            else:
                image = "blog/" + src

    return Post(
        title=title,
        date=date,
        iso_date=iso_utc(raw_date),
        slug=path.stem,
        url=f"/blog/{path.name}",
        description=description,
        teaser=teaser,
        image=image,
    )


GENERATED_MARK = "<!-- GENERATED_FROM_MD:"


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", text, re.S)
    if not m:
        return {}, text
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        meta[key.strip().lower()] = value
    return meta, text[m.end():]


def strip_md(text: str) -> str:
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[#>*_`~|-]", " ", text)
    return " ".join(text.split())


def render_markdown_body(body: str) -> str:
    try:
        import markdown as md_lib
    except ImportError as exc:
        raise SystemExit("渲染 .md 需要 markdown 库，请先执行：pip install -r requirements.txt") from exc
    rendered = md_lib.markdown(
        body,
        extensions=["extra", "toc", "sane_lists", "admonition"],
        output_format="html",
    )

    def figure_repl(m: re.Match[str]) -> str:
        tag = m.group(1)
        alt_m = re.search(r'\balt="([^"]*)"', tag)
        alt = html.unescape(alt_m.group(1)) if alt_m else ""
        if "loading=" not in tag:
            if tag.endswith("/>"):
                tag = tag[:-2].rstrip() + ' loading="lazy" />'
            else:
                tag = tag[:-1].rstrip() + ' loading="lazy">'
        return (f"<figure>{tag}<figcaption>{esc(alt)}</figcaption></figure>"
                if alt else f"<figure>{tag}</figure>")

    rendered = re.sub(r"<p>\s*(<img\b[^>]*>)\s*</p>", figure_repl, rendered)
    rendered = re.sub(r"(<table\b.*?</table>)", r'<div class="table-wrap">\1</div>', rendered, flags=re.S)
    return rendered


def render_post_html(slug: str, title: str, date: str, description: str,
                     teaser: str, body_html: str) -> str:
    canonical = f"{SITE}/blog/{slug}.html"
    teaser_meta = f'  <meta name="teaser" content="{esc(teaser)}">\n' if teaser else ""
    return f'''<!DOCTYPE html>
{GENERATED_MARK} {slug}.md -->
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} | {esc(SITE_NAME)}</title>
  <meta name="description" content="{esc(description)}">
{teaser_meta}  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="article">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:site_name" content="{esc(SITE_NAME)}">
  <meta name="twitter:card" content="summary">
  <link rel="alternate" href="/atom.xml" title="{esc(SITE_NAME)}" type="application/atom+xml">
  <link rel="stylesheet" href="../css/style.css">
</head>
<body class="page-post">
  <a class="skip-link" href="#main-content">跳到正文</a>

  <header class="site-header" id="header-wrapper">
    <div class="container header-inner">
      <div class="site-brand">
        <h1><a href="/">{esc(SITE_NAME)}</a></h1>
      </div>
      <button class="menu-toggle" id="menu-toggle" type="button" aria-controls="site-menu" aria-expanded="false" aria-label="打开菜单">
        <span class="menu-bar"></span>
        <span class="menu-bar"></span>
        <span class="menu-bar"></span>
      </button>
      <div class="header-right" id="site-menu">
        <nav class="site-nav" aria-label="主导航">
          <ul>
            <li><a href="/">Home</a></li>
            <li><a href="/p/about.html">About</a></li>
            <li><a href="/archives/">Blog</a></li>
          </ul>
        </nav>
        <form class="nav-search" action="https://www.google.com/search" method="get" role="search">
          <input class="nav-search-input" type="search" name="q" placeholder="Search..." aria-label="Search posts">
          <input type="hidden" name="sitesearch" value="sclrl220.github.io">
          <button class="nav-search-btn" type="submit" aria-label="Search">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
          </button>
        </form>
      </div>
    </div>
  </header>

  <main class="site-main" id="main-content">
    <div class="container post-full">
      <article>
        <h1 class="post-title">{esc(title)}</h1>
        <div class="post-meta">
          <time datetime="{esc(date)}">{esc(date)}</time>
          <span class="post-author">{esc(AUTHOR)}</span>
        </div>

        <div class="post-body">
{body_html}
        </div>
      </article>
    </div>
  </main>

  <footer class="site-footer" id="footer-wrapper">
    <div class="container">
      <div id="footer"></div>
      <div class="footer-bottom">
        <p class="copyright">&#169; <span id="footer-year">2026</span> <a href="/">{esc(SITE_NAME)}</a> · 保留所有权利 · 设计源自 <a class="credit" href="https://wbb.beauty" rel="noopener" target="_blank">WBB</a></p>
      </div>
    </div>
  </footer>

  <script src="../js/script.js"></script>
</body>
</html>
'''


def render_markdown_posts() -> set[Path]:
    generated: set[Path] = set()
    for md_path in sorted(BLOG_DIR.glob("*.md")):
        raw = read_text(md_path)
        meta, body = parse_front_matter(raw)
        title = meta.get("title", "").strip()
        if not title:
            h1 = re.search(r"^#\s+(.+?)\s*$", body, re.M)
            title = h1.group(1).strip() if h1 else md_path.stem
        date = meta.get("date", "").strip().replace("/", "-")
        if not date:
            dm = re.match(r"(\d{4}-\d{2}-\d{2})[-_]", md_path.stem)
            date = dm.group(1) if dm else ""
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            print(f"[skip] {md_path.name} 缺少有效 date（front matter 或文件名 YYYY-MM-DD- 前缀）")
            continue
        desc = meta.get("description", "").strip()
        if not desc:
            first_p = re.search(r"\A\s*(.*?)(?:\n\s*\n|$)", body, re.S)
            desc = strip_md(first_p.group(1))[:140] if first_p else ""
        teaser = meta.get("teaser", "").strip()
        out_html = render_post_html(
            md_path.stem, title, date, desc, teaser, render_markdown_body(body),
        )
        out_path = BLOG_DIR / (md_path.stem + ".html")
        write_text(out_path, out_html)
        generated.add(out_path)
        print(f"  [md] {md_path.name} -> {out_path.name}")
    # 清理由 .md 生成但源 .md 已删除的孤儿 HTML
    for html_path in sorted(BLOG_DIR.glob("*.html")):
        if html_path in generated:
            continue
        if GENERATED_MARK in read_text(html_path)[:200]:
            html_path.unlink()
            print(f"  [clean] 删除孤儿生成页 {html_path.name}")
    return generated


def load_posts() -> list[Post]:
    posts = []
    for path in sorted(BLOG_DIR.glob("*.html")):
        post = parse_post(path)
        if post:
            posts.append(post)
    posts.sort(key=lambda p: (p.date, p.slug), reverse=True)
    return posts


def replace_block(text: str, name: str, inner: str) -> str:
    begin = f"<!-- BEGIN:GENERATED:{name} -->"
    end = f"<!-- END:GENERATED:{name} -->"
    pattern = re.escape(begin) + r".*?" + re.escape(end)
    m = re.search(pattern, text, re.S)
    if not m:
        raise ValueError(f"页面中缺少生成标记: {name}")
    line_start = text.rfind("\n", 0, m.start()) + 1
    indent = re.match(r"[ \t]*", text[line_start:m.start()]).group(0)
    replacement = f"{begin}\n{inner}\n{indent}{end}"
    return text[:m.start()] + replacement + text[m.end():]


def render_featured(post: Post) -> str:
    image = (f'              <img class="image" src="{esc(post.image)}" alt="{esc(post.title)} 展示图">\n'
             if post.image else "")
    return (f'          <div class="widget">\n'
            f'            <div class="post-summary">\n'
            f'{image}'
            f'              <h3><a href="{esc(post.url)}">{esc(post.title)}</a></h3>\n'
            f'              <p>{esc(post.summary)}</p>\n'
            f'            </div>\n'
            f'          </div>')


def render_card(post: Post, index: int) -> str:
    if post.image:
        thumb = (f'          <a class="post-card-thumb" href="{esc(post.url)}" aria-label="{esc(post.title)}">\n'
                 f'            <img src="{esc(post.image)}" alt="{esc(post.title)} 展示图" loading="lazy">\n'
                 f'          </a>')
    else:
        thumb = (f'          <a class="post-card-thumb" href="{esc(post.url)}" aria-label="{esc(post.title)}">\n'
                 f'            <span class="thumb-placeholder">{index:02d}</span>\n'
                 f'          </a>')
    return (f'        <article class="post-card">\n'
            f'{thumb}\n'
            f'          <div class="post-card-body">\n'
            f'            <h3 class="post-card-title"><a href="{esc(post.url)}">{esc(post.title)}</a></h3>\n'
            f'            <p class="post-card-snippet">{esc(post.summary)}</p>\n'
            f'            <div class="post-card-meta">\n'
            f'              <time datetime="{esc(post.date)}">{esc(post.date)}</time>\n'
            f'              <a class="read-more" href="{esc(post.url)}">阅读全文 →</a>\n'
            f'            </div>\n'
            f'          </div>\n'
            f'        </article>')


def render_archive_items(posts: list[Post]) -> str:
    lines = ['      <ul class="archive-list">']
    for post in posts:
        lines.append('        <li class="archive-item">')
        lines.append(f'          <span class="archive-date">{esc(post.date[5:])}</span>')
        lines.append(f'          <span class="archive-title"><a href="{esc(post.url)}">{esc(post.title)}</a></span>')
        lines.append(f'          <p class="archive-snippet">{esc(post.summary)}</p>')
        lines.append('        </li>')
    lines.append('      </ul>')
    return "\n".join(lines)


def update_index(posts: list[Post]) -> None:
    path = ROOT / "index.html"
    text = read_text(path)
    featured = render_featured(posts[0]) if posts else "          <p>暂无文章。</p>"
    cards = "\n".join(render_card(p, i) for i, p in enumerate(posts, 1))
    text = replace_block(text, "featured", featured)
    text = replace_block(text, "posts", cards)
    write_text(path, text)


def archive_page_head(depth: int, title: str, description: str, canonical: str) -> str:
    prefix = "../" * depth
    full_title = f"{title} | {SITE_NAME}"
    full_url = SITE + canonical
    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(full_title)}</title>
  <meta name="description" content="{esc(description)}">
  <link rel="canonical" href="{esc(full_url)}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc(full_title)}">
  <meta property="og:url" content="{esc(full_url)}">
  <meta property="og:site_name" content="{esc(SITE_NAME)}">
  <meta name="twitter:card" content="summary">
  <link rel="alternate" href="/atom.xml" title="{esc(SITE_NAME)}" type="application/atom+xml">
  <link rel="stylesheet" href="{prefix}css/style.css">
</head>
<body class="page-archive">
  <a class="skip-link" href="#main-content">跳到正文</a>

  <header class="site-header" id="header-wrapper">
    <div class="container header-inner">
      <div class="site-brand">
        <h1><a href="/">{esc(SITE_NAME)}</a></h1>
      </div>
      <button class="menu-toggle" id="menu-toggle" type="button" aria-controls="site-menu" aria-expanded="false" aria-label="打开菜单">
        <span class="menu-bar"></span>
        <span class="menu-bar"></span>
        <span class="menu-bar"></span>
      </button>
      <div class="header-right" id="site-menu">
        <nav class="site-nav" aria-label="主导航">
          <ul>
            <li><a href="/">Home</a></li>
            <li><a href="/p/about.html">About</a></li>
            <li><a href="/archives/">Blog</a></li>
          </ul>
        </nav>
        <form class="nav-search" action="https://www.google.com/search" method="get" role="search">
          <input class="nav-search-input" type="search" name="q" placeholder="Search..." aria-label="Search posts">
          <input type="hidden" name="sitesearch" value="sclrl220.github.io">
          <button class="nav-search-btn" type="submit" aria-label="Search">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
          </button>
        </form>
      </div>
    </div>
  </header>

  <section class="blog-hero">
    <div class="container">
      <h1>{esc(title)}</h1>
      <!-- BEGIN:GENERATED:archive-count -->
      <p>0 posts · <a href="/archives/">View all posts</a></p>
      <!-- END:GENERATED:archive-count -->
    </div>
  </section>

  <main class="site-main" id="main-content">
    <div class="container post-full">
      <!-- BEGIN:GENERATED:archive -->
      <ul class="archive-list"></ul>
      <!-- END:GENERATED:archive -->
    </div>
  </main>

  <footer class="site-footer" id="footer-wrapper">
    <div class="container">
      <div id="footer"></div>
      <div class="footer-bottom">
        <p class="copyright">&#169; <span id="footer-year">2026</span> <a href="/">{esc(SITE_NAME)}</a> · 保留所有权利 · 设计源自 <a class="credit" href="https://wbb.beauty" rel="noopener" target="_blank">WBB</a></p>
      </div>
    </div>
  </footer>

  <script src="{prefix}js/script.js"></script>
</body>
</html>
'''


def write_archive_page(path: Path, depth: int, title: str, description: str,
                       canonical: str, body: str, count_text: str) -> None:
    if path.exists():
        text = read_text(path)
    else:
        text = archive_page_head(depth, title, description, canonical)
    text = replace_block(text, "archive-count", f"      {count_text}")
    text = replace_block(text, "archive", body)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text(path, text)


def update_archives(posts: list[Post]) -> None:
    expected: set[Path] = {ARCHIVES_DIR / "index.html"}

    years: dict[str, list[Post]] = {}
    months: dict[str, list[Post]] = {}
    for p in posts:
        years.setdefault(p.date[:4], []).append(p)
        months.setdefault(p.date[:7], []).append(p)

    overview = []
    for year in sorted(years, reverse=True):
        overview.append(f'      <a class="archive-year" href="/archives/{year}/">{year}</a>')
        overview.append(render_archive_items(years[year]))
    write_archive_page(
        ARCHIVES_DIR / "index.html", 1, "Blog", "All posts in chronological order. Browse at your own pace.",
        "/archives/", "\n".join(overview),
        f'<p>{len(posts)} post{"s" if len(posts) != 1 else ""} · Everything in chronological order. Browse at your own pace.</p>',
    )

    for year, yposts in years.items():
        ypath = ARCHIVES_DIR / year / "index.html"
        expected.add(ypath)
        body = f'      <a class="archive-year" href="/archives/{year}/">{year}</a>\n' + render_archive_items(yposts)
        write_archive_page(
            ypath, 1, f"Blog · {year}", f"All posts published in {year}.",
            f"/archives/{year}/", body,
            f'<p>{len(yposts)} post{"s" if len(yposts) != 1 else ""} · <a href="/archives/">View all posts</a></p>',
        )
    for ym, mposts in months.items():
        year, month = ym.split("-")
        mpath = ARCHIVES_DIR / year / month / "index.html"
        expected.add(mpath)
        body = f'      <a class="archive-year" href="/archives/{year}/{month}/">{year} / {month}</a>\n' + render_archive_items(mposts)
        write_archive_page(
            mpath, 2, f"Blog · {year}-{month}", f"All posts published in {year}-{month}.",
            f"/archives/{year}/{month}/", body,
            f'<p>{len(mposts)} post{"s" if len(mposts) != 1 else ""} · <a href="/archives/">View all posts</a></p>',
        )

    # 清理因文章删除或改期而不再需要的归档目录（仅限 4 位年份 / 2 位月份结构）
    if ARCHIVES_DIR.exists():
        for item in ARCHIVES_DIR.rglob("index.html"):
            if item in expected:
                continue
            parts = item.relative_to(ARCHIVES_DIR).parts
            is_year = len(parts) == 2 and bool(re.fullmatch(r"\d{4}", parts[0]))
            is_month = (len(parts) == 3 and bool(re.fullmatch(r"\d{4}", parts[0]))
                        and bool(re.fullmatch(r"\d{2}", parts[1])))
            if is_year or is_month:
                item.unlink()
                d = item.parent
                while d != ARCHIVES_DIR:
                    try:
                        d.rmdir()
                    except OSError:
                        break
                    d = d.parent


def update_atom(posts: list[Post]) -> None:
    updated = posts[0].iso_date if posts else "2026-01-01T00:00:00Z"
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom">',
        f'  <title>{esc(SITE_NAME)}</title>',
        '  <link href="/atom.xml" rel="self"/>',
        f'  <link href="{SITE}/"/>',
        f'  <updated>{updated}</updated>',
        f'  <id>{SITE}/</id>',
        '  <author>',
        f'    <name>{esc(AUTHOR)}</name>',
        '  </author>',
        '  <generator uri="http://hexo.io/">Hexo</generator>',
    ]
    for p in posts:
        url = SITE + p.url
        lines += [
            '  <entry>',
            f'    <title>{esc(p.title)}</title>',
            f'    <link href="{esc(url)}"/>',
            f'    <id>{esc(url)}</id>',
            f'    <published>{esc(p.iso_date)}</published>',
            f'    <updated>{esc(p.iso_date)}</updated>',
            f'    <summary type="html">{esc(p.description or p.summary)}</summary>',
            '  </entry>',
        ]
    lines.append('</feed>')
    write_text(ROOT / "atom.xml", "\n".join(lines) + "\n")


def update_sitemap(posts: list[Post]) -> None:
    lastmod = posts[0].date if posts else "2026-01-01"
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for url, date in [(f"{SITE}/", lastmod), (f"{SITE}/archives/", lastmod),
                      (f"{SITE}/p/about.html", lastmod)] + [
        (SITE + p.url, p.date) for p in posts
    ]:
        lines += ['  <url>', f'    <loc>{esc(url)}</loc>', f'    <lastmod>{esc(date)}</lastmod>', '  </url>']
    lines.append('</urlset>')
    write_text(ROOT / "sitemap.xml", "\n".join(lines) + "\n")


def main() -> None:
    render_markdown_posts()
    posts = load_posts()
    if not posts:
        raise SystemExit("blog/ 下没有可解析的文章，已停止以免清空首页。")
    update_index(posts)
    update_archives(posts)
    update_atom(posts)
    update_sitemap(posts)
    print(f"已生成 {len(posts)} 篇文章的索引：")
    for p in posts:
        print(f"  - {p.date}  {p.title}  {p.url}  首图={p.image or '(无)'}")


if __name__ == "__main__":
    main()
