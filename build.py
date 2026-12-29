#!/usr/bin/env python3
"""零依赖静态站点生成器。

只读 posts/*.md（已发布的），输出到 public/。
依赖：Python 3.8+ 标准库。无第三方包。

用法：python3 build.py

front matter（由 Copilot skill 写入）：
    title:       文章标题（= vault 里的笔记文件名，不含 .md）
    url:         完整线上地址，末段即 slug
    published:   YYYY-MM-DD，空则视为草稿
    tags:        状态标签，必须含 status/published 才构建
    created:     YYYY-MM-DD
    description: 一句话摘要，缺省取首段
    topics:      主题列表，生成 /topics/<主题>/

标题取自文件名（去掉 .md）。
正文支持：标题、段落、粗斜体、删除线、行内代码、围栏代码块、引用、
有序/无序/任务列表（含嵌套）、表格、链接、图片、分割线、
[[wikilink]]、![[图片]]、> [!type] callout。
不支持：数学公式、语法高亮、脚注、原始 HTML（转义，不 passthrough）。
"""
from __future__ import annotations

import html
import math
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parent
POSTS = ROOT / "posts"
IMAGES = POSTS / "images"
SITE = ROOT / "site"
OUT = ROOT / "public"

BASE = "https://sclrl220.github.io"
SITE_NAME = "半页"
AUTHOR = "sclrl220"

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif", ".bmp"}

CALLOUT_KIND = {
    "note": "blue", "info": "blue",
    "tip": "green", "success": "green", "check": "green",
    "important": "purple", "question": "purple", "help": "purple",
    "warning": "orange", "example": "orange",
    "caution": "yellow", "attention": "yellow",
    "danger": "red", "failure": "red", "bug": "red", "error": "red",
    "quote": "gray", "cite": "gray", "abstract": "gray",
    "todo": "gray", "summary": "gray",
}


# ---------------------------------------------------------------- 数据

@dataclass
class Post:
    src: Path
    title: str
    slug: str
    date: str
    created: str
    description: str
    topics: list
    body: str
    minutes: int = 1
    url: str = ""

    def __post_init__(self) -> None:
        self.url = f"/posts/{self.slug}/"


def read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def esc(value: str) -> str:
    return html.escape(value, quote=True)


# ---------------------------------------------------------------- front matter

FM_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.S)
KEY_RE = re.compile(r"^([A-Za-z_][\w-]*)\s*:\s*(.*)$")
ITEM_RE = re.compile(r"^\s*-\s+(.*)$")


def yaml_scalar(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    return raw


def yaml_value(raw: str):
    raw = raw.strip()
    if raw in ("[]", ""):
        return []
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [yaml_scalar(x) for x in inner.split(",") if x.strip()]
    return yaml_scalar(raw)


def parse_front_matter(text: str):
    """极简 YAML 子集：标量、行内列表、缩进列表。返回 (dict, body)。"""
    m = FM_RE.match(text)
    if not m:
        return {}, text
    meta: dict = {}
    key = None
    for raw in m.group(1).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        im = ITEM_RE.match(raw)
        if im and key is not None:
            if not isinstance(meta.get(key), list):
                meta[key] = []
            meta[key].append(yaml_scalar(im.group(1)))
            continue
        km = KEY_RE.match(raw)
        if km:
            key = km.group(1).lower()
            val = km.group(2).strip()
            meta[key] = None if val == "" else yaml_value(val)
    for k, v in list(meta.items()):
        if v is None:
            meta[k] = ""
    return meta, text[m.end():]


# ---------------------------------------------------------------- 工具

def slugify(value: str) -> str:
    value = unquote(value).strip().lower()
    value = re.sub(r"[^a-z0-9-]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    return value


def reading_minutes(text: str) -> int:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z0-9]+", text))
    return max(1, math.ceil((cjk + latin) / 350))


def strip_md(text: str) -> str:
    text = re.sub(r"!\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[\[([^\]|]+)(?:\|[^\]]*)?\]\]", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"[#>*_~|]", " ", text)
    text = " ".join(text.split())
    # 去掉中日韩字符之间因标记替换产生的多余空格
    return re.sub(r"(?<=[^\x00-\x7f]) (?=[^\x00-\x7f])", "", text)


def truncate(text: str, limit: int = 160) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rstrip() + " →"


MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]


def long_date(iso: str) -> str:
    """2025-10-20 → October 20, 2025"""
    try:
        y, m, d = iso.split("-")
        return f"{MONTHS[int(m) - 1]} {int(d)}, {y}"
    except (ValueError, IndexError):
        return iso


def ym(iso: str) -> str:
    """2025-10-20 → 2025 · 10"""
    return f"{iso[:4]} · {iso[5:7]}" if len(iso) >= 7 else iso


def heading_id(text: str) -> str:
    base = strip_md(text).lower()
    base = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", base)
    return base.strip("-") or "section"


def href(path: str) -> str:
    """站内绝对路径，非 ASCII 做百分号编码。"""
    return quote(path, safe="/#?&=%+")


# ---------------------------------------------------------------- 渲染上下文

@dataclass
class Ctx:
    titles: dict = field(default_factory=dict)   # 标题 -> url
    slugs: dict = field(default_factory=dict)    # slug -> url
    images: set = field(default_factory=set)     # posts/images 下的文件名

    def resolve(self, target: str):
        name = target.strip()
        name = re.sub(r"\.md$", "", name, flags=re.I)
        if name in self.titles:
            return self.titles[name]
        s = slugify(name)
        if s and s in self.slugs:
            return self.slugs[s]
        return None

    def wikilink(self, raw: str) -> str:
        target, _, alias = raw.partition("|")
        label = (alias or target).strip()
        url = self.resolve(target)
        if url:
            return f'<a href="{esc(href(url))}">{esc(label)}</a>'
        return esc(label)

    def embed(self, raw: str) -> str:
        target = raw.split("|")[0].strip()
        ext = Path(target).suffix.lower()
        if ext in IMAGE_EXT:
            if target in self.images:
                src = "/images/" + quote(target)
            else:
                src = "/images/" + quote(target)
            alt = Path(target).stem
            return f'<img src="{src}" alt="{esc(alt)}" loading="lazy">'
        url = self.resolve(target)
        label = Path(target).stem
        if url:
            return f'<a href="{esc(href(url))}">{esc(label)}</a>'
        return esc(label)

    def image(self, alt: str, src: str) -> str:
        src = src.strip()
        if src.startswith(("http://", "https://", "//", "/")):
            out = src
        else:
            out = "/images/" + quote(src.split("/")[-1])
        return f'<img src="{esc(out)}" alt="{esc(alt)}" loading="lazy">'

    def link(self, text: str, url: str) -> str:
        url = url.strip()
        ext = ' rel="noopener"' if url.startswith(("http://", "https://")) else ""
        return f'<a href="{esc(url)}"{ext}>{esc(text)}</a>'


# ---------------------------------------------------------------- 行内渲染

CODE_SPAN = re.compile(r"`([^`]+)`")

ATOMS = re.compile(
    r"!\[\[([^\]]+)\]\]"
    r"|!\[([^\]]*)\]\(([^)]+)\)"
    r"|\[\[([^\]]+)\]\]"
    r"|\[([^\]]*)\]\(([^)]+)\)"
)


def apply_emphasis(t: str) -> str:
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"__(.+?)__", r"<strong>\1</strong>", t)
    t = re.sub(r"~~(.+?)~~", r"<del>\1</del>", t)
    t = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"<em>\1</em>", t)
    return t


def render_segment(text: str, ctx: Ctx) -> str:
    stash: list = []

    def put(markup: str) -> str:
        stash.append(markup)
        return f"\x00{len(stash) - 1}\x00"

    def repl(m: re.Match) -> str:
        if m.group(1) is not None:
            return put(ctx.embed(m.group(1)))
        if m.group(2) is not None:
            return put(ctx.image(m.group(2), m.group(3)))
        if m.group(4) is not None:
            return put(ctx.wikilink(m.group(4)))
        return put(ctx.link(m.group(5), m.group(6)))

    text = ATOMS.sub(repl, text)
    text = html.escape(text)
    text = apply_emphasis(text)
    for i, markup in enumerate(stash):
        text = text.replace(f"\x00{i}\x00", markup)
    return text


def render_inline(text: str, ctx: Ctx) -> str:
    parts: list = []
    last = 0
    for m in CODE_SPAN.finditer(text):
        if m.start() > last:
            parts.append(render_segment(text[last:m.start()], ctx))
        parts.append(f"<code>{esc(m.group(1))}</code>")
        last = m.end()
    if last < len(text):
        parts.append(render_segment(text[last:], ctx))
    return "".join(parts)


# ---------------------------------------------------------------- 块级渲染

FENCE_RE = re.compile(r"^\s*(```|~~~)\s*([\w+-]*)\s*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
HR_RE = re.compile(r"^\s*([-*_])(?:\s*\1){2,}\s*$")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
QUOTE_RE = re.compile(r"^\s*>")
TABLE_SEP_RE = re.compile(r"^\s*\|?[\s:|-]*-[\s:|-]*\|?\s*$")
TASK_RE = re.compile(r"^\[([ xX])\]\s+(.*)$")
CALLOUT_RE = re.compile(r"^\[!(\w+)\]([+-])?\s*(.*)$")


def is_block_start(line: str) -> bool:
    if not line.strip():
        return True
    return bool(
        FENCE_RE.match(line)
        or HEADING_RE.match(line)
        or HR_RE.match(line)
        or LIST_RE.match(line)
        or QUOTE_RE.match(line)
    )


def render_nodes(nodes: list, ctx: Ctx) -> str:
    out: list = []
    i = 0
    while i < len(nodes):
        ordered = nodes[i]["ordered"]
        group = [nodes[i]]
        i += 1
        while i < len(nodes) and nodes[i]["ordered"] == ordered:
            group.append(nodes[i])
            i += 1
        tag = "ol" if ordered else "ul"
        items: list = []
        for n in group:
            text = n["text"]
            cls = ""
            tm = TASK_RE.match(text)
            if tm:
                checked = " checked" if tm.group(1).lower() == "x" else ""
                inner = (f'<input type="checkbox" disabled{checked}> '
                         f"{render_inline(tm.group(2), ctx)}")
                cls = ' class="task"'
            else:
                inner = render_inline(text, ctx)
            if n["lines"]:
                inner += render_blocks(n["lines"], ctx)
            if n["children"]:
                inner += render_nodes(n["children"], ctx)
            items.append(f"<li{cls}>{inner}</li>")
        out.append(f"<{tag}>{''.join(items)}</{tag}>")
    return "\n".join(out)


def collect_list(lines: list, i: int):
    n = len(lines)
    block: list = []
    base = None
    while i < n:
        line = lines[i]
        if not line.strip():
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            if j < n:
                nxt = lines[j]
                ind = len(nxt) - len(nxt.lstrip())
                if LIST_RE.match(nxt) or (base is not None and ind > base):
                    block.append("")
                    i = j
                    continue
            break
        m = LIST_RE.match(line)
        if m:
            ind = len(m.group(1).expandtabs(4))
            if base is None:
                base = ind
            block.append(line)
            i += 1
            continue
        ind = len(line) - len(line.lstrip())
        if base is not None and ind > base and block:
            block.append(line)
            i += 1
            continue
        break
    return block, i


def render_list(block: list, ctx: Ctx) -> str:
    root: list = []
    stack: list = []
    for line in block:
        if not line.strip():
            continue
        m = LIST_RE.match(line)
        if m:
            indent = len(m.group(1).expandtabs(4))
            ordered = m.group(2)[0].isdigit()
            node = {"ordered": ordered, "text": m.group(3), "lines": [], "children": []}
            while stack and stack[-1][0] > indent:
                stack.pop()
            if stack and stack[-1][0] == indent:
                stack.pop()          # 同级 → 兄弟节点，回到父级再挂
            if stack:
                stack[-1][1]["children"].append(node)
            else:
                root.append(node)
            stack.append((indent, node))
        elif stack:
            stack[-1][1]["lines"].append(line.strip())
    return render_nodes(root, ctx)


def render_table(rows: list, ctx: Ctx) -> str:
    def cells(line: str) -> list:
        line = line.strip()
        if line.startswith("|"):
            line = line[1:]
        if line.endswith("|"):
            line = line[:-1]
        return [c.strip() for c in line.split("|")]

    head = cells(rows[0])
    body = [cells(r) for r in rows[2:]]
    th = "".join(f"<th>{render_inline(c, ctx)}</th>" for c in head)
    trs = []
    for r in body:
        tds = "".join(f"<td>{render_inline(c, ctx)}</td>" for c in r)
        trs.append(f"<tr>{tds}</tr>")
    return (f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead>'
            f"<tbody>{''.join(trs)}</tbody></table></div>")


def render_quote(inner: list, ctx: Ctx) -> str:
    m = CALLOUT_RE.match(inner[0].strip()) if inner else None
    if not m:
        return f"<blockquote>{render_blocks(inner, ctx)}</blockquote>"
    kind = m.group(1).lower()
    title = m.group(3).strip() or kind.capitalize()
    colour = CALLOUT_KIND.get(kind, "cyan")
    body = render_blocks(inner[1:], ctx)
    return (f'<div class="callout callout-{colour}">'
            f'<p class="callout-title">{esc(title)}</p>'
            f'<div class="callout-body">{body}</div></div>')


def is_cjk(ch: str) -> bool:
    o = ord(ch)
    return (0x2E80 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF
            or 0xFF00 <= o <= 0xFF60 or 0x3000 <= o <= 0x303F
            or 0xFE30 <= o <= 0xFE4F)


def join_para(lines: list) -> str:
    """段内软换行合并。中日韩字符之间不加空格，其余加空格。"""
    out = lines[0]
    for nxt in lines[1:]:
        if not out or not nxt:
            out += nxt
            continue
        if is_cjk(out[-1]) or is_cjk(nxt[0]):
            out += nxt
        else:
            out += " " + nxt
    return out


def render_blocks(lines: list, ctx: Ctx) -> str:
    out: list = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]

        if not line.strip():
            i += 1
            continue

        fm = FENCE_RE.match(line)
        if fm:
            fence = fm.group(1)
            lang = fm.group(2)
            buf: list = []
            i += 1
            while i < n and not re.match(rf"^\s*{re.escape(fence)}\s*$", lines[i]):
                buf.append(lines[i])
                i += 1
            i += 1
            cls = f' class="lang-{esc(lang)}"' if lang else ""
            out.append(f"<pre><code{cls}>{esc(chr(10).join(buf))}</code></pre>")
            continue

        hm = HEADING_RE.match(line)
        if hm:
            level = len(hm.group(1))
            text = hm.group(2)
            out.append(f'<h{level} id="{esc(heading_id(text))}">'
                       f"{render_inline(text, ctx)}</h{level}>")
            i += 1
            continue

        if HR_RE.match(line):
            out.append("<hr>")
            i += 1
            continue

        if ("|" in line and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1])
                and "|" in lines[i + 1]):
            rows = [line, lines[i + 1]]
            i += 2
            while i < n and lines[i].strip() and "|" in lines[i]:
                rows.append(lines[i])
                i += 1
            out.append(render_table(rows, ctx))
            continue

        if QUOTE_RE.match(line):
            buf = []
            while i < n and (QUOTE_RE.match(lines[i]) or
                             (lines[i].strip() and buf and
                              not is_block_start(lines[i]))):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(render_quote(buf, ctx))
            continue

        if LIST_RE.match(line):
            block, i = collect_list(lines, i)
            out.append(render_list(block, ctx))
            continue

        buf = []
        while i < n and lines[i].strip() and not is_block_start(lines[i]):
            buf.append(lines[i].strip())
            i += 1
        if buf:
            out.append(f"<p>{render_inline(join_para(buf), ctx)}</p>")
        else:
            i += 1
    return "\n".join(out)


def render_markdown(body: str, ctx: Ctx) -> str:
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    return render_blocks(body.split("\n"), ctx)


# ---------------------------------------------------------------- 模板

def fill(template: str, tokens: dict) -> str:
    for key, value in tokens.items():
        template = template.replace("{{" + key + "}}", str(value))
    left = re.search(r"\{\{([A-Z_]+)\}\}", template)
    if left:
        raise SystemExit(f"模板存在未替换占位符: {left.group(1)}")
    return template


def page(fragment_name: str, ctx_tokens: dict, *, title: str, description: str,
         canonical: str, og_type: str = "website") -> str:
    layout = read_text(SITE / "layout.html")
    fragment = read_text(SITE / fragment_name)
    content = fill(fragment, ctx_tokens)
    brand = ctx_tokens.get("HEADER_BRAND") or (
        f'<a class="site-name" href="/">{esc(SITE_NAME)}</a>'
    )
    return fill(layout, {
        "TITLE": esc(title),
        "DESCRIPTION": esc(description),
        "CANONICAL": esc(canonical),
        "OG_TYPE": og_type,
        "SITE_NAME": esc(SITE_NAME),
        "HEADER_BRAND": brand,
        "YEAR": ctx_tokens.get("YEAR", ""),
        "CONTENT": content,
    })


# ---------------------------------------------------------------- 载入文章

def load_posts() -> list:
    posts: list = []
    seen: dict = {}
    for src in sorted(POSTS.glob("*.md")):
        meta, body = parse_front_matter(read_text(src))
        tags = meta.get("tags") or []
        if isinstance(tags, str):
            tags = [tags]
        tags = [str(t).strip() for t in tags]
        published = str(meta.get("published", "")).strip()
        if ("status/published" not in tags
                or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", published)):
            print(f"  [draft] {src.name}")
            continue

        title = str(meta.get("title", "")).strip() or src.stem
        slug = slugify(str(meta.get("slug", "")) or "")
        if not slug:
            url = str(meta.get("url", "")).strip()
            slug = slugify(url.rstrip("/").split("/")[-1]) if url else ""
        if not slug:
            slug = slugify(title)
        if not slug:
            raise SystemExit(f"[error] {src.name} 无法推导 slug，请补 url 字段")
        if slug in seen:
            raise SystemExit(f"[error] slug 冲突: {slug}（{seen[slug]} 与 {src.name}）")
        seen[slug] = src.name

        description = str(meta.get("description", "")).strip()
        if not description:
            first = re.search(r"\A\s*(.*?)(?:\n\s*\n|\Z)", body, re.S)
            description = truncate(strip_md(first.group(1))) if first else ""
        topics = meta.get("topics") or []
        if isinstance(topics, str):
            topics = [topics] if topics else []

        posts.append(Post(
            src=src,
            title=title,
            slug=slug,
            date=published,
            created=str(meta.get("created", "")).strip(),
            description=description,
            topics=[str(t).strip() for t in topics if str(t).strip()],
            body=body,
            minutes=reading_minutes(strip_md(body)),
        ))
    posts.sort(key=lambda p: (p.date, p.slug), reverse=True)
    return posts


# ---------------------------------------------------------------- 生成

def topic_rows(items: list) -> str:
    return "\n".join(
        f'<li><time datetime="{esc(p.date)}">{esc(p.date)}</time>'
        f'<a href="{esc(href(p.url))}">{esc(p.title)}</a></li>'
        for p in items
    )


def home_rows(items: list) -> str:
    """首页 Writing 段：年份 · 月份 + 标题。"""
    return "\n".join(
        f'<li><time datetime="{esc(p.date)}">{esc(ym(p.date))}</time>'
        f'<a href="{esc(href(p.url))}">{esc(p.title)}</a></li>'
        for p in items
    )


def topic_links(topics: dict) -> str:
    """首页 Topics 段：逗号分隔的主题链接。"""
    return ", ".join(
        f'<a href="{esc(href("/topics/" + t + "/"))}">{esc(t)}</a>'
        for t in sorted(topics)
    )


def topic_index_rows(topics: dict) -> str:
    """主题索引页：按文章数降序、名称升序。"""
    ordered = sorted(topics.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    return "\n".join(
        f'<li><a href="{esc(href("/topics/" + t + "/"))}">{esc(t)}</a>'
        f'<span class="topic-count">{len(items)}</span></li>'
        for t, items in ordered
    )


def build() -> None:
    posts = load_posts()
    ctx = Ctx(
        titles={p.title: p.url for p in posts},
        slugs={p.slug: p.url for p in posts},
        images={f.name for f in IMAGES.iterdir()} if IMAGES.is_dir() else set(),
    )

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    year = posts[0].date[:4] if posts else "2026"

    # 文章页
    for p in posts:
        body_html = render_markdown(p.body, ctx)
        topics_html = ""
        if p.topics:
            links = "".join(
                f'<a class="topic" href="{esc(href("/topics/" + t + "/"))}">{esc(t)}</a>'
                for t in p.topics
            )
            topics_html = f'<p class="topics">{links}</p>'
        html_out = page(
            "post.html",
            {
                "POST_TITLE": esc(p.title),
                "POST_DATE": esc(p.date),
                "POST_MINUTES": p.minutes,
                "POST_AUTHOR": esc(AUTHOR),
                "POST_TOPICS": topics_html,
                "POST_BODY": body_html,
                "YEAR": year,
            },
            title=f"{p.title} · {SITE_NAME}",
            description=p.description,
            canonical=BASE + href(p.url),
            og_type="article",
        )
        write_text(OUT / "posts" / p.slug / "index.html", html_out)

    # 主题索引（首页 Topics 段与主题页共用）
    topics: dict = {}
    for p in posts:
        for t in p.topics:
            topics.setdefault(t, []).append(p)

    # 首页：Latest + Topics + Writing 三段
    if posts:
        latest = posts[0]
        tokens = {
            "HOME_CLASS": "",
            "POST_TITLE": esc(latest.title),
            "POST_URL": esc(href(latest.url)),
            "POST_DATE_ISO": esc(latest.date),
            "POST_DATE_LONG": esc(long_date(latest.date)),
            "POST_MINUTES": latest.minutes,
            "POST_EXCERPT": esc(truncate(latest.description, 200)),
            "TOPIC_LINKS": topic_links(topics),
            "POST_ROWS": home_rows(posts),
            "YEAR": year,
        }
    else:
        tokens = {
            "HOME_CLASS": " is-empty",
            "POST_TITLE": "", "POST_URL": "", "POST_DATE_ISO": "",
            "POST_DATE_LONG": "", "POST_MINUTES": "", "POST_EXCERPT": "",
            "TOPIC_LINKS": "", "POST_ROWS": "", "YEAR": year,
        }
    write_text(OUT / "index.html", page(
        "index.html", tokens,
        title=SITE_NAME,
        description="没有喧闹，没有噱头，只写值得落笔的东西。",
        canonical=BASE + "/",
    ))

    # 列表页
    write_text(OUT / "writing" / "index.html", page(
        "writing.html",
        {"POST_ROWS": topic_rows(posts), "POST_COUNT": len(posts), "YEAR": year},
        title=f"Writing · {SITE_NAME}",
        description="全部文章，按时间倒序。",
        canonical=BASE + "/writing/",
    ))

    # 主题索引页
    write_text(OUT / "topics" / "index.html", page(
        "topics.html",
        {"TOPIC_ROWS": topic_index_rows(topics), "TOPIC_COUNT": len(topics),
         "POST_COUNT": len(posts), "YEAR": year},
        title=f"Topics · {SITE_NAME}",
        description="全部主题，按文章数排序。",
        canonical=BASE + "/topics/",
    ))

    # 主题页
    for t, items in topics.items():
        brand = (
            f'<nav class="crumb" aria-label="面包屑">'
            f'<a href="/">{esc(SITE_NAME)}</a> <span class="sep">/</span> '
            f'<a href="/writing/">Writing</a></nav>'
        )
        write_text(OUT / "topics" / t / "index.html", page(
            "topic.html",
            {"TOPIC_NAME": esc(t), "HEADER_BRAND": brand,
             "POST_ROWS": home_rows(items),
             "POST_COUNT": len(items), "YEAR": year},
            title=f"Topics / {t} · {SITE_NAME}",
            description=f"主题「{t}」下的全部文章。",
            canonical=BASE + href(f"/topics/{t}/"),
        ))

    # 静态资源
    shutil.copyfile(SITE / "style.css", OUT / "style.css")
    for icon in ("favicon.jpg", "favicon.png", "favicon.ico"):
        src_icon = SITE / icon
        if src_icon.is_file():
            shutil.copyfile(src_icon, OUT / icon)
    write_text(OUT / "about.html", page(
        "about.html", {"YEAR": year},
        title=f"About · {SITE_NAME}",
        description=f"关于 {SITE_NAME}。",
        canonical=BASE + "/about.html",
    ))
    shutil.copyfile(SITE / "404.html", OUT / "404.html")

    if IMAGES.is_dir():
        shutil.copytree(IMAGES, OUT / "images")

    # RSS
    updated = f"{posts[0].date}T00:00:00Z" if posts else f"{year}-01-01T00:00:00Z"
    entries: list = []
    for p in posts:
        link = BASE + href(p.url)
        entries.append(
            "  <entry>\n"
            f"    <title>{esc(p.title)}</title>\n"
            f'    <link href="{esc(link)}"/>\n'
            f"    <id>{esc(link)}</id>\n"
            f"    <published>{esc(p.date)}T00:00:00Z</published>\n"
            f"    <updated>{esc(p.date)}T00:00:00Z</updated>\n"
            f'    <summary type="html">{esc(p.description)}</summary>\n'
            "  </entry>"
        )
    atom = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"  <title>{esc(SITE_NAME)}</title>\n"
        '  <link href="/atom.xml" rel="self"/>\n'
        f'  <link href="{BASE}/"/>\n'
        f"  <updated>{updated}</updated>\n"
        f"  <id>{BASE}/</id>\n"
        f"  <author><name>{esc(AUTHOR)}</name></author>\n"
        + "\n".join(entries) + ("\n" if entries else "")
        + "</feed>\n"
    )
    write_text(OUT / "atom.xml", atom)

    # Sitemap
    lastmod = posts[0].date if posts else f"{year}-01-01"
    urls = [(f"{BASE}/", lastmod), (f"{BASE}/writing/", lastmod),
            (f"{BASE}/topics/", lastmod), (f"{BASE}/about.html", lastmod)]
    urls += [(BASE + href(p.url), p.date) for p in posts]
    urls += [(BASE + href(f"/topics/{t}/"),
              max(x.date for x in items)) for t, items in topics.items()]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, date in urls:
        sm.append(f"  <url><loc>{esc(loc)}</loc>"
                  f"<lastmod>{esc(date)}</lastmod></url>")
    sm.append("</urlset>")
    write_text(OUT / "sitemap.xml", "\n".join(sm) + "\n")

    # .nojekyll：禁用 Jekyll 处理，避免下划线目录被吞
    write_text(OUT / ".nojekyll", "")

    print(f"\n已生成 {len(posts)} 篇文章 → {OUT}")
    for p in posts:
        print(f"  - {p.date}  {p.title}  {p.url}")
    if topics:
        print(f"主题页 {len(topics)} 个：{'、'.join(sorted(topics))}")


if __name__ == "__main__":
    sys.exit(build())
