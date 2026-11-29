#!/usr/bin/env python3
"""Static blog generator: Markdown posts in, a colourful interactive website out.

    pip install markdown
    python build_site.py            # builds into ./docs (downloads CISA KEV data)
    python build_site.py --offline  # skip the download, use cached data if any
"""
import argparse
import html
import json
import re
import shutil
import urllib.request
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

import markdown

# ---------------- Settings: edit these ----------------
SITE_NAME = "Security Signal"
TAGLINE = "Practical cybersecurity analysis for security and IT leaders"
AUTHOR = "VK-Vikram Kolekar"
SITE_URL = "https://security-signal.github.io/VK"
BASE_PATH = "/VK"
TOPICS = ["Vulnerabilities", "Application Security", "Risk and Compliance",
          "AI and Security", "SOC and Operations"]
TOPIC_COLOURS = {
    "Latest Breaches": "#ef4444", "Breach Case-Study": "#8b5cf6",
    "ai-and-security": "#f59e0b", "Automations": "#06b6d4",
    "soc-and-operations": "#10b981",
}
KEV_URL = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
KEV_LIMIT_PAGE = 300
# ------------------------------------------------------

ROOT = Path(__file__).parent
CONTENT = ROOT / "content" / "posts"
OUT = ROOT / "docs"
DATA = ROOT / "data"
STATIC = ROOT / "static"
FALLBACK_COLOURS = ["#3b82f6", "#ec4899", "#14b8a6", "#f97316", "#84cc16", "#a855f7"]

LIGHT = ("--bg:#f3f6fb;--card:#ffffff;--ink:#0b1f3a;--muted:#5b6b82;--line:#e1e7f0;"
         "--accent:#0b8f82;--warn:#b45309;--hero1:#0b1f3a;--hero2:#0e7c86;"
         "--shadow:0 10px 24px rgba(11,31,58,.12)")
DARK = ("--bg:#08132a;--card:#0f2347;--ink:#eaf0f8;--muted:#9fb1c9;--line:#22406d;"
        "--accent:#2dd4bf;--warn:#f5a623;--hero1:#0a1a38;--hero2:#0b6f78;"
        "--shadow:0 10px 24px rgba(0,0,0,.4)")

CSS = """
:root{@@LIGHT@@}
@media(prefers-color-scheme:dark){:root:not([data-theme="light"]){@@DARK@@}}
:root[data-theme="dark"]{@@DARK@@}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--accent)}
.wrap{max-width:1120px;margin:0 auto;padding:0 20px}
#pb{position:fixed;top:0;left:0;height:4px;width:0;background:linear-gradient(90deg,#2dd4bf,#3b82f6,#8b5cf6);z-index:60}
header.site{position:sticky;top:0;z-index:50;background:var(--card);border-bottom:1px solid var(--line);backdrop-filter:blur(8px)}
.top{display:flex;align-items:center;gap:14px;padding:12px 0;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;font-weight:800;font-size:1.35rem;color:var(--ink);text-decoration:none;letter-spacing:-.5px}
.brand svg{width:30px;height:30px;fill:var(--accent)}
.brand span{color:var(--accent)}
.grow{flex:1}
.ibtn{display:inline-flex;align-items:center;gap:6px;background:transparent;color:var(--ink);border:1px solid var(--line);border-radius:10px;padding:7px 11px;font:inherit;font-size:.88rem;cursor:pointer}
.ibtn:hover{border-color:var(--accent);color:var(--accent)}
.ibtn svg{width:17px;height:17px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.ibtn kbd{font-size:.7rem;border:1px solid var(--line);border-radius:4px;padding:0 5px;color:var(--muted)}
nav.topics{display:flex;gap:6px;flex-wrap:wrap;padding:0 0 12px}
nav.topics a{color:var(--muted);text-decoration:none;font-weight:600;font-size:.88rem;padding:5px 12px;border-radius:999px;border:1px solid transparent}
nav.topics a:hover{color:var(--ink);border-color:var(--c,var(--accent));background:color-mix(in srgb,var(--c,var(--accent)) 12%,transparent)}
nav.topics a:before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--c,var(--accent));margin-right:7px}
main{padding:26px 0 60px}
h1.page{font-size:2rem;letter-spacing:-.6px;margin:.2rem 0 1rem}
.hero-banner{background:linear-gradient(120deg,var(--hero1),var(--hero2),var(--hero1));background-size:220% 220%;animation:flow 16s ease infinite;color:#fff;border-radius:18px;padding:34px 30px;margin-bottom:26px;position:relative;overflow:hidden}
.hero-banner:after{content:"";position:absolute;right:-70px;top:-70px;width:280px;height:280px;border-radius:50%;background:radial-gradient(circle,rgba(45,212,191,.38),transparent 70%)}
.hero-banner h1{margin:0 0 8px;font-size:2.2rem;letter-spacing:-.9px;line-height:1.12;position:relative}
.hero-banner p{margin:0 0 20px;color:#cfe3ee;max-width:580px;position:relative}
.stats{display:flex;gap:12px;flex-wrap:wrap;position:relative}
.stat{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);border-radius:12px;padding:10px 18px}
.stat b{display:block;font-size:1.6rem;line-height:1.1}
.stat span{font-size:.72rem;color:#cfe3ee;text-transform:uppercase;letter-spacing:1.1px}
@keyframes flow{0%{background-position:0% 50%}50%{background-position:100% 50%}100%{background-position:0% 50%}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 16px}
.filters button{font:inherit;font-size:.85rem;font-weight:600;background:var(--card);color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:6px 14px;cursor:pointer}
.filters button:hover{color:var(--ink);border-color:var(--accent)}
.filters button.on{background:var(--accent);border-color:var(--accent);color:#fff}
.layout{display:grid;grid-template-columns:2fr 1fr;gap:28px;align-items:start}
@media(max-width:860px){.layout{grid-template-columns:1fr}}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:18px}
.card{background:var(--card);border:1px solid var(--line);border-top:4px solid var(--tc,var(--accent));border-radius:14px;padding:18px 20px;transition:transform .15s,box-shadow .15s}
.card:hover{transform:translateY(-4px);box-shadow:var(--shadow)}
.card h3{margin:.35rem 0;font-size:1.1rem;line-height:1.3}
.card h3 a,.card h2 a{color:var(--ink);text-decoration:none}
.card h3 a:hover,.card h2 a:hover{color:var(--tc,var(--accent))}
.card p{margin:.4rem 0;color:var(--muted);font-size:.93rem}
.card.big{margin-bottom:20px;padding:24px 26px}
.card.big h2{font-size:1.7rem;line-height:1.2;letter-spacing:-.6px;margin:.4rem 0}
.chip{display:inline-block;font-size:.7rem;font-weight:800;letter-spacing:1.2px;text-transform:uppercase;color:var(--tc,var(--accent));text-decoration:none}
.meta{color:var(--muted);font-size:.84rem}
aside .card{margin-bottom:18px;border-top-color:var(--accent)}
aside .card:hover{transform:none;box-shadow:none}
aside h4{margin:0 0 10px;font-size:.78rem;letter-spacing:1.3px;text-transform:uppercase;color:var(--warn)}
.kev{list-style:none;margin:0;padding:0;font-size:.88rem}
.kev li{padding:8px 0;border-bottom:1px solid var(--line)}
.kev li:last-child{border:0}
.kev b{display:inline-block;color:var(--ink)}
.pill{display:inline-block;font-size:.66rem;font-weight:800;letter-spacing:.6px;text-transform:uppercase;border-radius:999px;padding:1px 8px;margin-left:6px;background:#ef444422;color:#ef4444;border:1px solid #ef444455}
.tcount{display:flex;justify-content:space-between;padding:6px 0;font-size:.92rem;border-bottom:1px solid var(--line)}
.tcount a{color:var(--ink);text-decoration:none;font-weight:600}
.tcount a:before{content:"";display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--c);margin-right:8px}
.tcount:last-child{border:0}
svg.chart{width:100%;height:auto}
svg.chart rect{fill:var(--accent);opacity:.85}
svg.chart rect:hover{opacity:1;fill:#3b82f6}
svg.chart text{fill:var(--muted);font-size:9px;text-anchor:middle}
article.post{max-width:760px;margin:0 auto}
article.post h1{font-size:2.3rem;line-height:1.14;letter-spacing:-.9px;margin:.4rem 0}
article.post h2{margin-top:2.2rem;line-height:1.25;padding-top:.4rem;border-top:1px solid var(--line)}
article.post blockquote{border-left:4px solid var(--tc,var(--accent));margin:1.2rem 0;padding:.2rem 1rem;color:var(--muted)}
article.post code{background:var(--line);padding:1px 5px;border-radius:4px;font-size:.9em}
article.post img{max-width:100%;border-radius:10px}
.toc{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--tc,var(--accent));border-radius:10px;padding:10px 18px;margin:18px 0;font-size:.92rem}
.toc ul{margin:4px 0;padding-left:18px}
.toc>ul{padding-left:4px;list-style:none}
.share{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0}
.pn{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:34px 0}
.pn a{display:block;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px;text-decoration:none;color:var(--ink);font-weight:600;font-size:.95rem}
.pn a:hover{border-color:var(--accent)}
.pn small{display:block;color:var(--muted);font-weight:500}
.tools{display:flex;gap:12px;flex-wrap:wrap;align-items:center;margin:0 0 14px}
.tools input[type=search]{flex:1;min-width:220px;font:inherit;padding:9px 14px;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--ink)}
.scroll{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:12px}
table{width:100%;border-collapse:collapse;font-size:.88rem}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-size:.74rem;letter-spacing:.7px;text-transform:uppercase;white-space:nowrap}
th.s{cursor:pointer}th.s:hover{color:var(--accent)}
tbody tr:hover{background:color-mix(in srgb,var(--accent) 8%,transparent)}
.tag-r{color:#ef4444;font-weight:700}
.sx{position:fixed;inset:0;background:rgba(5,12,28,.65);z-index:80;display:flex;justify-content:center;align-items:flex-start;padding:12vh 16px}
.sx>div{width:100%;max-width:620px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px}
.sx input{width:100%;font:inherit;font-size:1.05rem;padding:11px 14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}
.sx ul{list-style:none;margin:10px 0 0;padding:0}
.sx li a{display:block;padding:9px 12px;border-radius:8px;text-decoration:none;color:var(--ink)}
.sx li a:hover,.sx li a:focus{background:color-mix(in srgb,var(--accent) 14%,transparent)}
.sx small{color:var(--muted)}
footer{border-top:1px solid var(--line);color:var(--muted);font-size:.85rem;padding:26px 0}
"""

JS = r"""
(function(){
var root=document.documentElement;
function q(s){return document.querySelector(s)}
function qa(s){return Array.prototype.slice.call(document.querySelectorAll(s))}
var tb=q('#tt');
if(tb)tb.addEventListener('click',function(){
  var cur=root.getAttribute('data-theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
  var nx=cur==='dark'?'light':'dark';root.setAttribute('data-theme',nx);
  try{localStorage.setItem('theme',nx)}catch(e){}
});
var pb=q('#pb'),art=q('article.post');
if(pb&&art)addEventListener('scroll',function(){
  var r=art.getBoundingClientRect(),h=r.height-innerHeight;
  pb.style.width=Math.max(0,Math.min(100,(-r.top/Math.max(h,1))*100))+'%';
});
var fb=qa('.filters button');
fb.forEach(function(b){b.addEventListener('click',function(){
  fb.forEach(function(x){x.classList.remove('on')});b.classList.add('on');
  var f=b.getAttribute('data-f');
  qa('.card[data-t]').forEach(function(c){c.hidden=!(f==='all'||c.getAttribute('data-t')===f)});
})});
var sx=q('#sx'),si=q('#si'),sr=q('#sr'),idx=null;
function run(){
  if(!sr)return;sr.innerHTML='';if(!idx)return;
  var s=si.value.toLowerCase().trim();
  idx.filter(function(p){return !s||(p.t+' '+p.s+' '+p.c).toLowerCase().indexOf(s)>-1}).slice(0,8).forEach(function(p){
    var li=document.createElement('li'),a=document.createElement('a'),sm=document.createElement('small');
    a.href=BASE+p.u;a.textContent=p.t;sm.textContent=' '+p.c;a.appendChild(sm);li.appendChild(a);sr.appendChild(li);
  });
}
function openS(){
  if(!sx)return;sx.hidden=false;si.value='';si.focus();
  if(!idx){fetch(BASE+'/search.json').then(function(r){return r.json()}).then(function(d){idx=d;run()}).catch(function(){})}else run();
}
function closeS(){if(sx)sx.hidden=true}
var sb=q('#sb');if(sb)sb.addEventListener('click',openS);
if(sx){sx.addEventListener('click',function(e){if(e.target===sx)closeS()});si.addEventListener('input',run)}
addEventListener('keydown',function(e){
  var tag=(document.activeElement||{}).tagName;
  if(e.key==='/'&&tag!=='INPUT'){e.preventDefault();openS()}
  if(e.key==='Escape')closeS();
});
var kq=q('#kq'),kr=q('#kr'),kc=q('#kc');
function kf(){
  var s=kq.value.toLowerCase(),r=kr.checked,n=0;
  qa('#kt tbody tr').forEach(function(tr){
    var ok=(!s||tr.textContent.toLowerCase().indexOf(s)>-1)&&(!r||tr.getAttribute('data-r')==='1');
    tr.hidden=!ok;if(ok)n++;
  });
  kc.textContent=n+' shown';
}
if(kq){kq.addEventListener('input',kf);kr.addEventListener('change',kf);kf()}
qa('th.s').forEach(function(th,i){th.addEventListener('click',function(){
  var tbody=q('#kt tbody'),rows=qa('#kt tbody tr'),asc=th.getAttribute('data-a')!=='1';
  rows.sort(function(a,b){
    var x=a.children[i].textContent,y=b.children[i].textContent;
    return asc?x.localeCompare(y):y.localeCompare(x);
  });
  th.setAttribute('data-a',asc?'1':'0');rows.forEach(function(r){tbody.appendChild(r)});
})});
})();
"""

ICON_SHIELD = '<svg viewBox="0 0 24 24"><path d="M12 2l8 3v6c0 5-3.4 9.4-8 11-4.6-1.6-8-6-8-11V5z"/></svg>'
ICON_SEARCH = '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.5" y2="16.5"/></svg>'
ICON_THEME = '<svg viewBox="0 0 24 24"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>'


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def esc(s):
    return html.escape(str(s), quote=True)


def link(path):
    return BASE_PATH + path


def fmt(d):
    return d.strftime("%d %b %Y")


def colour(slug):
    if slug in TOPIC_COLOURS:
        return TOPIC_COLOURS[slug]
    return FALLBACK_COLOURS[sum(map(ord, slug)) % len(FALLBACK_COLOURS)]


KNOWN_KEYS = {"title", "date", "topic", "summary", "author", "draft"}


def split_front_matter(raw):
    raw = raw.lstrip("\ufeff").replace("\r\n", "\n")
    m = re.match(r"^\s*---[ \t]*\n(.*?)\n[ \t]*---[ \t]*(?:\n|$)(.*)$", raw, re.S)
    if m:
        block, body = m.group(1), m.group(2)
    else:
        # Forgiving fallback: leading "key: value" lines even if the --- lines were lost
        lines, i = raw.lstrip().split("\n"), 0
        while i < len(lines) and re.match(r"^\s*([A-Za-z]+)\s*:", lines[i]) \
                and lines[i].split(":", 1)[0].strip().lower() in KNOWN_KEYS:
            i += 1
        block, body = "\n".join(lines[:i]), "\n".join(lines[i:])
    meta = {}
    for line in block.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, body


def parse_post(path):
    meta, body = split_front_matter(path.read_text(encoding="utf-8"))
    if meta.get("draft", "").lower() == "true":
        return None
    try:
        d = datetime.strptime(meta.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        d = date.fromtimestamp(path.stat().st_mtime)
    topic = meta.get("topic") or "General"
    md = markdown.Markdown(extensions=["extra", "sane_lists", "toc"],
                           extension_configs={"toc": {"toc_depth": "2-3"}})
    body_html = md.convert(body)
    toc = md.toc if md.toc.count("<li>") >= 3 else ""
    words = len(re.findall(r"\w+", body))
    return {
        "slug": path.stem,
        "title": meta.get("title", path.stem.replace("-", " ").title()),
        "date": d, "topic": topic, "tslug": slugify(topic),
        "summary": meta.get("summary", ""),
        "author": meta.get("author", AUTHOR),
        "body": body_html, "toc": toc,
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


def layout(title, body, desc="", topics=None, path="/", tc=None, extra_top=""):
    nav = "".join(f'<a href="{link("/topics/" + s + "/")}" style="--c:{colour(s)}">{esc(n)}</a>'
                  for s, n in (topics or {}).items())
    nav += f'<a href="{link("/vulnerabilities/")}" style="--c:#ef4444">Exploited vulnerabilities</a>'
    nav += f'<a href="{link("/archive/")}" style="--c:#64748b">Archive</a>'
    full = f"{title} | {SITE_NAME}" if title else SITE_NAME
    canon = f'<link rel="canonical" href="{esc(SITE_URL + path)}">' if SITE_URL else ""
    style = f' style="--tc:{tc}"' if tc else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(full)}</title>
<meta name="description" content="{esc(desc or TAGLINE)}">
<meta property="og:title" content="{esc(full)}"><meta property="og:description" content="{esc(desc or TAGLINE)}">
{canon}
<link rel="alternate" type="application/rss+xml" title="{esc(SITE_NAME)}" href="{link('/feed.xml')}">
<script>try{{var t=localStorage.getItem('theme');if(t)document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}</script>
<style>{CSS.replace("@@LIGHT@@", LIGHT).replace("@@DARK@@", DARK)}</style></head><body{style}>
<div id="pb"></div>
<header class="site"><div class="wrap">
<div class="top"><a class="brand" href="{link('/')}">{ICON_SHIELD}<div>{esc(SITE_NAME)}<span>.</span></div></a><div class="grow"></div>
<button class="ibtn" id="sb" aria-label="Search">{ICON_SEARCH} Search <kbd>/</kbd></button>
<a class="ibtn" href="{link('/feed.xml')}" aria-label="RSS feed">RSS</a>
<button class="ibtn" id="tt" aria-label="Toggle dark mode">{ICON_THEME}</button></div>
<nav class="topics">{nav}</nav></div></header>
<main><div class="wrap">{body}</div></main>
<div class="sx" id="sx" hidden><div><input id="si" type="search" placeholder="Search posts..." aria-label="Search posts"><ul id="sr"></ul></div></div>
<footer><div class="wrap">&copy; {date.today().year} {esc(AUTHOR)}. Vulnerability data from the
<a href="https://www.cisa.gov/known-exploited-vulnerabilities-catalog">CISA Known Exploited Vulnerabilities Catalog</a>.</div></footer>
<script>var BASE={json.dumps(BASE_PATH)};{JS}</script>
</body></html>"""


def card(p, big=False):
    cls = "card big" if big else "card"
    h = "h2" if big else "h3"
    summ = f"<p>{esc(p['summary'])}</p>" if p["summary"] else ""
    return (f'<div class="{cls}" data-t="{p["tslug"]}" style="--tc:{colour(p["tslug"])}">'
            f'<a class="chip" href="{link("/topics/" + p["tslug"] + "/")}">{esc(p["topic"])}</a>'
            f'<{h}><a href="{link("/posts/" + p["slug"] + "/")}">{esc(p["title"])}</a></{h}>{summ}'
            f'<div class="meta">{fmt(p["date"])} &middot; {p["minutes"]} min read</div></div>')


def kev_sidebar(kev):
    if not kev:
        return ""
    items = "".join(
        f'<li><b>{esc(v.get("cveID", ""))}</b>'
        f'{"<span class=pill>Ransomware</span>" if v.get("knownRansomwareCampaignUse") == "Known" else ""}<br>'
        f'{esc(v.get("vendorProject", ""))} {esc(v.get("product", ""))}'
        f'<div class="meta">Added {esc(v.get("dateAdded", ""))}</div></li>' for v in kev[:6])
    return (f'<div class="card"><h4>Newly exploited</h4><ul class="kev">{items}</ul>'
            f'<a href="{link("/vulnerabilities/")}">See the full list</a></div>')


def month_chart(kev):
    today = date.today()
    months = []
    y, m = today.year, today.month
    for _ in range(12):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    counts = {k: 0 for k in months}
    for v in kev:
        try:
            d = datetime.strptime(v.get("dateAdded", ""), "%Y-%m-%d")
        except ValueError:
            continue
        if (d.year, d.month) in counts:
            counts[(d.year, d.month)] += 1
    top = max(counts.values()) or 1
    bars = ""
    for i, (k, c) in enumerate(counts.items()):
        h = round(80 * c / top)
        label = date(k[0], k[1], 1).strftime("%b")
        bars += (f'<rect x="{i * 25 + 3}" y="{90 - h}" width="19" height="{max(h, 1)}" rx="3">'
                 f'<title>{label} {k[0]}: {c} added</title></rect>'
                 f'<text x="{i * 25 + 12}" y="104">{label[0]}</text>')
    return (f'<div class="card"><h4>Added per month (last 12)</h4>'
            f'<svg class="chart" viewBox="0 0 300 110" role="img" aria-label="Exploited vulnerabilities added per month">{bars}</svg></div>')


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

    def L(title, body, desc="", path="/", tc=None):
        return layout(title, body, desc, topics, path, tc)

    # Home
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    last30 = sum(1 for v in kev if v.get("dateAdded", "") >= cutoff)
    ransom = sum(1 for v in kev if v.get("knownRansomwareCampaignUse") == "Known")
    stats = (f'<div class="stats"><div class="stat"><b>{len(posts)}</b><span>Articles</span></div>'
             f'<div class="stat"><b>{len(kev):,}</b><span>Exploited vulns tracked</span></div>'
             f'<div class="stat"><b>{last30}</b><span>Added in 30 days</span></div>'
             f'<div class="stat"><b>{ransom:,}</b><span>Ransomware-linked</span></div></div>') if kev else \
            f'<div class="stats"><div class="stat"><b>{len(posts)}</b><span>Articles</span></div></div>'
    banner = f'<section class="hero-banner"><h1>{esc(TAGLINE)}</h1><p>Analysis, checklists and live exploited-vulnerability tracking for people who run security.</p>{stats}</section>'
    topic_counts = {s: sum(1 for p in posts if p["tslug"] == s) for s in topics}
    filt = '<div class="filters"><button class="on" data-f="all">All</button>' + "".join(
        f'<button data-f="{s}">{esc(n)}</button>' for s, n in topics.items() if topic_counts[s]) + "</div>"
    if posts:
        main_col = filt + card(posts[0], big=True) + '<div class="grid">' + "".join(card(p) for p in posts[1:9]) + "</div>"
    else:
        main_col = "<p>No posts yet. Add Markdown files to content/posts/ and rebuild.</p>"
    tlist = "".join(f'<div class="tcount" style="--c:{colour(s)}"><a href="{link("/topics/" + s + "/")}">{esc(n)}</a><span class="meta">{topic_counts[s]}</span></div>'
                    for s, n in topics.items())
    side = kev_sidebar(kev) + (month_chart(kev) if kev else "") + f'<div class="card"><h4>Topics</h4>{tlist}</div>'
    write("index.html", L("", f'{banner}<div class="layout"><section>{main_col}</section><aside>{side}</aside></div>'))

    # Posts
    for i, p in enumerate(posts):
        newer = posts[i - 1] if i > 0 else None
        older = posts[i + 1] if i + 1 < len(posts) else None
        pn = ""
        if newer or older:
            pn = '<div class="pn">' + (f'<a href="{link("/posts/" + older["slug"] + "/")}"><small>&larr; Older</small>{esc(older["title"])}</a>' if older else "<span></span>") \
                 + (f'<a href="{link("/posts/" + newer["slug"] + "/")}"><small>Newer &rarr;</small>{esc(newer["title"])}</a>' if newer else "<span></span>") + "</div>"
        url = f'{SITE_URL}/posts/{p["slug"]}/' if SITE_URL else ""
        share = (f'<div class="share"><a class="ibtn" href="https://www.linkedin.com/sharing/share-offsite/?url={esc(url)}">Share on LinkedIn</a>'
                 f'<a class="ibtn" href="{link("/topics/" + p["tslug"] + "/")}">More in {esc(p["topic"])}</a></div>') if url else ""
        toc = p["toc"].replace('<div class="toc">', '<div class="toc"><b>In this article</b>', 1) if p["toc"] else ""
        body = (f'<article class="post"><a class="chip" href="{link("/topics/" + p["tslug"] + "/")}">{esc(p["topic"])}</a>'
                f'<h1>{esc(p["title"])}</h1><div class="meta">By {esc(p["author"])} &middot; {fmt(p["date"])} &middot; {p["minutes"]} min read</div>'
                f'{toc}{p["body"]}{share}{pn}</article>')
        write(f'posts/{p["slug"]}/index.html', L(p["title"], body, p["summary"], f'/posts/{p["slug"]}/', colour(p["tslug"])))

    # Topic pages
    for s, name in topics.items():
        tp = [p for p in posts if p["tslug"] == s]
        inner = '<div class="grid">' + "".join(card(p) for p in tp) + "</div>" if tp else "<p>Nothing here yet.</p>"
        write(f"topics/{s}/index.html", L(name, f'<h1 class="page">{esc(name)}</h1>{inner}', path=f"/topics/{s}/", tc=colour(s)))

    # Archive
    rows = "".join(f'<tr><td>{fmt(p["date"])}</td><td><a href="{link("/posts/" + p["slug"] + "/")}">{esc(p["title"])}</a></td>'
                   f'<td>{esc(p["topic"])}</td></tr>' for p in posts)
    write("archive/index.html", L("Archive", f'<h1 class="page">Archive</h1><div class="scroll"><table><tr><th>Date</th><th>Title</th><th>Topic</th></tr>{rows}</table></div>', path="/archive/"))

    # Exploited vulnerabilities (CISA KEV)
    if kev:
        krows = "".join(
            f'<tr data-r="{1 if v.get("knownRansomwareCampaignUse") == "Known" else 0}"><td>{esc(v.get("cveID", ""))}</td>'
            f'<td>{esc(v.get("vendorProject", ""))}<br>{esc(v.get("product", ""))}</td>'
            f'<td>{esc(v.get("vulnerabilityName", ""))}</td><td>{esc(v.get("dateAdded", ""))}</td><td>{esc(v.get("dueDate", ""))}</td>'
            f'<td class="{"tag-r" if v.get("knownRansomwareCampaignUse") == "Known" else ""}">{esc(v.get("knownRansomwareCampaignUse", ""))}</td></tr>'
            for v in kev[:KEV_LIMIT_PAGE])
        kbody = (f'<h1 class="page">Exploited vulnerabilities</h1><p class="meta">Latest {min(len(kev), KEV_LIMIT_PAGE)} of {len(kev):,} entries in the '
                 f'CISA Known Exploited Vulnerabilities Catalog, refreshed at each build ({date.today().isoformat()}). Click a column heading to sort.</p>'
                 f'<div class="tools"><input id="kq" type="search" placeholder="Filter by CVE, vendor, product..." aria-label="Filter">'
                 f'<label><input id="kr" type="checkbox"> Ransomware-linked only</label><span class="meta" id="kc"></span></div>'
                 f'<div class="scroll"><table id="kt"><thead><tr><th class="s">CVE</th><th class="s">Vendor / product</th><th class="s">Name</th>'
                 f'<th class="s">Added</th><th class="s">Due</th><th class="s">Ransomware use</th></tr></thead><tbody>{krows}</tbody></table></div>')
    else:
        kbody = '<h1 class="page">Exploited vulnerabilities</h1><p>Data not available in this build. Rebuild with internet access.</p>'
    write("vulnerabilities/index.html", L("Exploited vulnerabilities", kbody, path="/vulnerabilities/", tc="#ef4444"))

    write("404.html", L("Not found", '<h1 class="page">Page not found</h1><p><a href="' + link("/") + '">Back to the homepage</a></p>'))
    write("search.json", json.dumps([{"t": p["title"], "s": p["summary"], "c": p["topic"], "u": f"/posts/{p['slug']}/"} for p in posts], ensure_ascii=False))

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
