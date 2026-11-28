#!/usr/bin/env python3
"""Tiny static blog generator: Markdown posts in, a complete website out.

    pip install markdown
    python build_site.py            # builds into ./docs (downloads CISA KEV data)
    python build_site.py --offline  # skip the download, use cached data if any

Publish the ./docs folder on GitHub Pages, Netlify, Cloudflare Pages, etc.
"""
import argparse
import html
import json
import re
import shutil
import urllib.request
from datetime import date, datetime, timezone
from email.utils import format_datetime
from pathlib import Path

import markdown

# ---------------- Settings: edit these ----------------
SITE_NAME = "Security Signal"
TAGLINE = "Practical cybersecurity analysis for security and IT leaders"
AUTHOR = "Vikram Kolekar (VK)"
SITE_URL = "https://VK.github.io/security-signal"      # e.g. "https://yourname.github.io/security-signal" (needed for RSS + sitemap)
BASE_PATH = "/security-signal"     # "" for a root domain; "/repo-name" for a GitHub Pages project site
TOPICS = ["Lates Breaches","Vulnerabilities", "Application Security", "Risk and Compliance",
          "AI and Security", "SOC and Operations"]
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
KEV_LIMIT_PAGE = 100
# ------------------------------------------------------

ROOT = Path(__file__).parent
CONTENT = ROOT / "content" / "posts"
OUT = ROOT / "docs"
DATA = ROOT / "data"
STATIC = ROOT / "static"

CSS = """
:root{--bg:#f6f8fb;--card:#fff;--ink:#0b1f3a;--muted:#5b6b82;--line:#e1e7f0;--accent:#0b8f82;--warn:#b86e00}
@media(prefers-color-scheme:dark){:root{--bg:#0a1730;--card:#10264a;--ink:#eaf0f8;--muted:#9fb1c9;--line:#22406d;--accent:#2dd4bf;--warn:#f5a623}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--accent)}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
header.site{border-bottom:1px solid var(--line);background:var(--card)}
.top{display:flex;justify-content:space-between;align-items:center;padding:16px 0 6px;gap:12px;flex-wrap:wrap}
.brand{font-weight:800;font-size:1.45rem;color:var(--ink);text-decoration:none;letter-spacing:-.5px}
.brand span{color:var(--accent)}
.tagline{color:var(--muted);font-size:.88rem}
nav.topics{display:flex;gap:18px;flex-wrap:wrap;padding:6px 0 14px;font-size:.92rem}
nav.topics a{color:var(--muted);text-decoration:none;font-weight:600}
nav.topics a:hover{color:var(--accent)}
main{padding:28px 0 56px}
h1.page{font-size:2rem;letter-spacing:-.6px;margin:.2rem 0 1.2rem}
.layout{display:grid;grid-template-columns:2fr 1fr;gap:28px}
@media(max-width:820px){.layout{grid-template-columns:1fr}}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px}
.card h3{margin:.3rem 0;font-size:1.12rem;line-height:1.3}
.card h3 a,.hero h2 a{color:var(--ink);text-decoration:none}
.card h3 a:hover,.hero h2 a:hover{color:var(--accent)}
.card p{margin:.4rem 0;color:var(--muted);font-size:.95rem}
.hero{border-left:6px solid var(--accent);margin-bottom:22px}
.hero h2{font-size:1.9rem;line-height:1.2;letter-spacing:-.6px;margin:.3rem 0}
.chip{display:inline-block;font-size:.72rem;font-weight:800;letter-spacing:1.2px;text-transform:uppercase;color:var(--accent);text-decoration:none}
.meta{color:var(--muted);font-size:.85rem}
aside .card{margin-bottom:18px}
aside h4{margin:0 0 8px;font-size:.8rem;letter-spacing:1.2px;text-transform:uppercase;color:var(--warn)}
.kev{list-style:none;margin:0;padding:0;font-size:.9rem}
.kev li{padding:8px 0;border-bottom:1px solid var(--line)}
.kev li:last-child{border:0}
.kev b{display:block}
article.post{max-width:740px;margin:0 auto}
article.post h1{font-size:2.2rem;line-height:1.15;letter-spacing:-.8px;margin:.4rem 0}
article.post h2{margin-top:2rem;line-height:1.25}
article.post blockquote{border-left:4px solid var(--accent);margin:1.2rem 0;padding:.2rem 1rem;color:var(--muted)}
article.post code{background:var(--line);padding:1px 5px;border-radius:4px;font-size:.9em}
.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:.88rem}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-size:.78rem;letter-spacing:.6px;text-transform:uppercase}
.tag-r{color:var(--warn);font-weight:700}
footer{border-top:1px solid var(--line);color:var(--muted);font-size:.85rem;padding:24px 0}
"""


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def esc(s):
    return html.escape(str(s), quote=True)


def link(path):
    return BASE_PATH + path


def fmt(d):
    return d.strftime("%d %b %Y")


def parse_post(path):
    raw = path.read_text(encoding="utf-8")
    meta, body = {}, raw
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", raw, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip().strip('"').strip("'")
        body = m.group(2)
    if meta.get("draft", "").lower() == "true":
        return None
    try:
        d = datetime.strptime(meta.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        d = date.fromtimestamp(path.stat().st_mtime)
    topic = meta.get("topic") or "General"
    words = len(re.findall(r"\w+", body))
    return {
        "slug": path.stem,
        "title": meta.get("title", path.stem.replace("-", " ").title()),
        "date": d, "topic": topic, "tslug": slugify(topic),
        "summary": meta.get("summary", ""),
        "author": meta.get("author", AUTHOR),
        "body": markdown.markdown(body, extensions=["extra", "sane_lists"]),
        "minutes": max(1, round(words / 220)),
    }


def load_kev(offline):
    DATA.mkdir(exist_ok=True)
    cache = DATA / "kev.json"
    if not offline:
        try:
            req = urllib.request.Request(KEV_URL, headers={"User-Agent": "static-site-builder/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                cache.write_bytes(r.read())
        except Exception as e:
            print("KEV download failed (using cache if present):", e)
    if cache.exists():
        try:
            items = json.loads(cache.read_text(encoding="utf-8")).get("vulnerabilities", [])
            return sorted(items, key=lambda v: v.get("dateAdded", ""), reverse=True)
        except Exception as e:
            print("Could not read KEV cache:", e)
    return []


def write(rel, text):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def layout(title, body, desc="", topics=None, path="/"):
    nav = "".join(f'<a href="{link("/topics/" + s + "/")}">{esc(n)}</a>' for s, n in (topics or {}).items())
    nav += f'<a href="{link("/vulnerabilities/")}">Exploited vulnerabilities</a>'
    nav += f'<a href="{link("/archive/")}">Archive</a><a href="{link("/feed.xml")}">RSS</a>'
    full = f"{title} | {SITE_NAME}" if title else SITE_NAME
    canon = f'<link rel="canonical" href="{esc(SITE_URL + path)}">' if SITE_URL else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc or TAGLINE)}">
{canon}
<link rel="alternate" type="application/rss+xml" title="{esc(SITE_NAME)}" href="{link('/feed.xml')}">
<style>{CSS}</style></head><body>
<header class="site"><div class="wrap">
<div class="top"><a class="brand" href="{link('/')}">{esc(SITE_NAME)}<span>.</span></a>
<span class="tagline">{esc(TAGLINE)}</span></div>
<nav class="topics">{nav}</nav></div></header>
<main><div class="wrap">{body}</div></main>
<footer><div class="wrap">&copy; {date.today().year} {esc(AUTHOR)}. Vulnerability data from the
<a href="https://www.cisa.gov/known-exploited-vulnerabilities-catalog">CISA Known Exploited Vulnerabilities Catalog</a>.</div></footer>
</body></html>"""


def card(p, hero=False):
    cls = "card hero" if hero else "card"
    h = "h2" if hero else "h3"
    summ = f"<p>{esc(p['summary'])}</p>" if p["summary"] else ""
    return (f'<div class="{cls}"><a class="chip" href="{link("/topics/" + p["tslug"] + "/")}">{esc(p["topic"])}</a>'
            f'<{h}><a href="{link("/posts/" + p["slug"] + "/")}">{esc(p["title"])}</a></{h}>{summ}'
            f'<div class="meta">{fmt(p["date"])} &middot; {p["minutes"]} min read</div></div>')


def kev_sidebar(kev):
    if not kev:
        return ""
    items = "".join(
        f'<li><b>{esc(v.get("cveID", ""))}</b>{esc(v.get("vendorProject", ""))} {esc(v.get("product", ""))}'
        f'<div class="meta">Added {esc(v.get("dateAdded", ""))}</div></li>' for v in kev[:6])
    return (f'<div class="card"><h4>Newly exploited</h4><ul class="kev">{items}</ul>'
            f'<a href="{link("/vulnerabilities/")}">See the full list</a></div>')


def build(offline):
    posts = [p for f in sorted(CONTENT.glob("*.md")) if (p := parse_post(f))]
    posts.sort(key=lambda p: p["date"], reverse=True)
    kev = load_kev(offline)
    topics = {slugify(t): t for t in TOPICS}
    for p in posts:
        topics.setdefault(p["tslug"], p["topic"])

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    if STATIC.exists():
        shutil.copytree(STATIC, OUT, dirs_exist_ok=True)
    (OUT / ".nojekyll").write_text("")

    def L(title, body, desc="", path="/"):
        return layout(title, body, desc, topics, path)

    # Home
    if posts:
        main_col = card(posts[0], hero=True) + '<div class="grid">' + "".join(card(p) for p in posts[1:7]) + "</div>"
    else:
        main_col = "<p>No posts yet. Add Markdown files to content/posts/ and rebuild.</p>"
    write("index.html", L("", f'<div class="layout"><section>{main_col}</section><aside>{kev_sidebar(kev)}</aside></div>'))

    # Posts
    for p in posts:
        body = (f'<article class="post"><a class="chip" href="{link("/topics/" + p["tslug"] + "/")}">{esc(p["topic"])}</a>'
                f'<h1>{esc(p["title"])}</h1><div class="meta">By {esc(p["author"])} &middot; {fmt(p["date"])} &middot; {p["minutes"]} min read</div>'
                f'{p["body"]}</article>')
        write(f'posts/{p["slug"]}/index.html', L(p["title"], body, p["summary"], f'/posts/{p["slug"]}/'))

    # Topic pages
    for s, name in topics.items():
        tp = [p for p in posts if p["tslug"] == s]
        inner = '<div class="grid">' + "".join(card(p) for p in tp) + "</div>" if tp else "<p>Nothing here yet.</p>"
        write(f"topics/{s}/index.html", L(name, f'<h1 class="page">{esc(name)}</h1>{inner}', path=f"/topics/{s}/"))

    # Archive
    rows = "".join(f'<tr><td>{fmt(p["date"])}</td><td><a href="{link("/posts/" + p["slug"] + "/")}">{esc(p["title"])}</a></td>'
                   f'<td>{esc(p["topic"])}</td></tr>' for p in posts)
    write("archive/index.html", L("Archive", f'<h1 class="page">Archive</h1><div class="scroll"><table><tr><th>Date</th><th>Title</th><th>Topic</th></tr>{rows}</table></div>', path="/archive/"))

    # Exploited vulnerabilities (CISA KEV)
    if kev:
        krows = "".join(
            f'<tr><td>{esc(v.get("cveID", ""))}</td><td>{esc(v.get("vendorProject", ""))}<br>{esc(v.get("product", ""))}</td>'
            f'<td>{esc(v.get("vulnerabilityName", ""))}</td><td>{esc(v.get("dateAdded", ""))}</td><td>{esc(v.get("dueDate", ""))}</td>'
            f'<td class="{"tag-r" if v.get("knownRansomwareCampaignUse") == "Known" else ""}">{esc(v.get("knownRansomwareCampaignUse", ""))}</td></tr>'
            for v in kev[:KEV_LIMIT_PAGE])
        kbody = (f'<h1 class="page">Exploited vulnerabilities</h1><p class="meta">Latest {min(len(kev), KEV_LIMIT_PAGE)} entries from the '
                 f'CISA Known Exploited Vulnerabilities Catalog, refreshed at each build ({date.today().isoformat()}).</p>'
                 f'<div class="scroll"><table><tr><th>CVE</th><th>Vendor / product</th><th>Name</th><th>Added</th><th>Due</th><th>Ransomware use</th></tr>{krows}</table></div>')
    else:
        kbody = '<h1 class="page">Exploited vulnerabilities</h1><p>Data not available in this build. Rebuild with internet access.</p>'
    write("vulnerabilities/index.html", L("Exploited vulnerabilities", kbody, path="/vulnerabilities/"))

    write("404.html", L("Not found", '<h1 class="page">Page not found</h1><p><a href="' + link("/") + '">Back to the homepage</a></p>'))

    # RSS and sitemap (need SITE_URL for absolute links)
    if SITE_URL:
        items = "".join(
            f'<item><title>{esc(p["title"])}</title><link>{esc(SITE_URL + "/posts/" + p["slug"] + "/")}</link>'
            f'<guid>{esc(SITE_URL + "/posts/" + p["slug"] + "/")}</guid>'
            f'<pubDate>{format_datetime(datetime(p["date"].year, p["date"].month, p["date"].day, tzinfo=timezone.utc))}</pubDate>'
            f'<description>{esc(p["summary"])}</description></item>' for p in posts[:30])
        write("feed.xml", f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{esc(SITE_NAME)}</title>'
                          f'<link>{esc(SITE_URL)}</link><description>{esc(TAGLINE)}</description>{items}</channel></rss>')
        urls = ["/", "/archive/", "/vulnerabilities/"] + [f"/posts/{p['slug']}/" for p in posts] + [f"/topics/{s}/" for s in topics]
        write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
              + "".join(f"<url><loc>{esc(SITE_URL + u)}</loc></url>" for u in urls) + "</urlset>")
    else:
        print("Note: set SITE_URL to generate feed.xml and sitemap.xml.")

    print(f"Built {len(posts)} posts, {len(topics)} topics, {len(kev)} KEV entries into {OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="skip downloading CISA KEV data")
    build(ap.parse_args().offline)
