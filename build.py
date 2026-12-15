#!/usr/bin/env python3
"""posts/*.json 글을 docs/ 아래 HTML로 만든다. (_로 시작하는 파일은 예시라 건너뜀)

사용법:  python3 build.py            -> docs/ 에 빌드
         python3 build.py --preview  -> 예시 글(_example.json)까지 preview/ 에 빌드
"""
import html
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
POSTS = ROOT / "posts"
SITE_NAME = "쇼핑 추천 노트"
DISCLOSURE = "이 포스팅은 네이버 쇼핑 커넥트 활동의 일환으로, 판매 발생 시 수수료를 제공받습니다."
CTA_TEXT = "제품 자세히 알아보기 >>"
# 카테고리: (글 JSON의 category 값, 화면 이름). 늘릴 때는 여기에 한 줄 추가.
CATEGORIES = [
    ("electronics", "전자제품"),
    ("living", "생활용품"),
]
CAT_NAME = dict(CATEGORIES)

e = html.escape


def rich(text):
    """본문 문단: <b>, <br> 정도만 허용하는 단순 HTML 문자열을 그대로 쓴다."""
    return text


def cta(p):
    return (
        "<div class='cta'>"
        f"<div class='cta-bar'>{e(p['product'])}</div>"
        f"<a class='cta-link' href='{e(p['link'])}' target='_blank' rel='sponsored nofollow noopener'>"
        f"{CTA_TEXT} <span>{e(p['link'])}</span></a>"
        "</div>"
    )


def card(p):
    img = f"<img src='{e(p['image'])}' alt='{e(p['product'])}' loading='lazy'>" if p.get("image") else ""
    return (
        f"<a class='pcard' href='{e(p['link'])}' target='_blank' rel='sponsored nofollow noopener'>"
        f"<div class='pcard-img'>{img}</div>"
        f"<div class='pcard-body'><b>{e(p['product'])}</b>"
        f"<span>{e(p.get('seller', ''))}</span><em>naver.me</em></div></a>"
    )


def features(b):
    tiles = []
    for i, it in enumerate(b["items"], 1):
        visual = (
            f"<img src='{e(it['image'])}' alt='{e(it['a'] + it['b'])}' loading='lazy'>"
            if it.get("image")
            else f"<div class='ft-emoji'>{it.get('emoji', '✨')}</div>"
        )
        tiles.append(
            "<div class='ft'>"
            f"<div class='ft-visual'><span class='ft-num'>{i:02d}</span>{visual}</div>"
            f"<h4><span>{e(it['a'])}</span><strong>{e(it['b'])}</strong></h4>"
            f"<p>{e(it['desc'])}</p></div>"
        )
    head = ""
    if b.get("kicker") or b.get("big") or b.get("sub"):
        head = (
            "<div class='ft-head'>"
            + (f"<p>{e(b['kicker'])}</p>" if b.get("kicker") else "")
            + (f"<h3>{e(b['big'])}</h3>" if b.get("big") else "")
            + (f"<h4>{e(b['sub'])}</h4>" if b.get("sub") else "")
            + "</div>"
        )
    return f"<section class='features'>{head}<div class='ft-grid'>{''.join(tiles)}</div></section>"


def block(b, p):
    if isinstance(b, str):
        if b == "{cta}":
            return cta(p) + card(p)
        if b == "{photo}":
            return f"<figure class='hero'><img src='{e(p['image'])}' alt='{e(p['product'])}'><figcaption>{e(p['product'])}</figcaption></figure>" if p.get("image") else ""
        return f"<p>{rich(b)}</p>"
    t = b["type"]
    if t == "h3":
        return f"<h3 class='sub'>{e(b['text'])}</h3>"
    if t == "features":
        return features(b)
    if t == "img":
        cap = f"<figcaption>{e(b['caption'])}</figcaption>" if b.get("caption") else ""
        return f"<figure><img src='{e(b['src'])}' alt='{e(b['alt'])}' loading='lazy'>{cap}</figure>"
    raise ValueError(f"모르는 블록: {t}")


RECENT = 5  # 홈의 각 묶음에 보여 줄 최근 글 수


def nav(up, current=None):
    links = ([("index.html", "홈", "home")]
             + [(f"category/{k}.html", n, k) for k, n in CATEGORIES]
             + [("all.html", "전체 글", "all")])
    return "<nav class='cats'>" + "".join(
        f"<a href='{up}{href}'" + (" class='on'" if key == current else "") + f">{e(name)}</a>"
        for href, name, key in links
    ) + "</nav>"


def page(title, desc, body, depth=0, current="__none__"):
    up = "../" * depth
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="stylesheet" href="{up}style.css"></head>
<body><header class="top"><a class="logo" href="{up}index.html">{SITE_NAME}</a>{nav(up, current)}</header>
<main>{body}</main>
<footer class="foot">© {SITE_NAME}</footer></body></html>"""


def post_html(p):
    body = "".join(block(b, p) for b in p["body"])
    cat = p["category"]
    art = (
        "<article class='post'>"
        f"<a class='cat-label' href='../category/{e(cat)}.html'>{e(CAT_NAME[cat])}</a>"
        f"<h1 class='title'>{e(p['title'])}</h1>"
        f"<div class='meta'>{e(p['date'])}</div>"
        f"<div class='notice'>“{DISCLOSURE}”</div>"
        f"<h2 class='headline'>{e(p.get('headline', p['title']))}</h2>"
        f"{body}"
        f"<div class='notice end'>{DISCLOSURE}</div>"
        "</article>"
    )
    return page(p["title"], p.get("desc", ""), art, depth=1, current=cat)


def list_html(posts, up):
    if not posts:
        return "<p class='empty'>아직 글이 없어요.</p>"
    items = "".join(
        f"<li><a href='{up}posts/{e(p['slug'])}.html'>"
        + (f"<img src='{up}{e(p['image'][3:] if p['image'].startswith('../') else p['image'])}' alt='' loading='lazy'>" if p.get("image") else "")
        + f"<div><em>{e(CAT_NAME[p['category']])}</em><b>{e(p['title'])}</b><span>{e(p['date'])}</span></div></a></li>"
        for p in posts
    )
    return f"<ul class='list'>{items}</ul>"


def section(title, posts, more_href):
    more = (f"<a class='more' href='{more_href}'>전체보기 ({len(posts)}) ›</a>" if posts else "")
    return (f"<section class='sec'><div class='sec-head'><h2>{e(title)}</h2>{more}</div>"
            f"{list_html(posts[:RECENT], '')}</section>")


def index_html(posts):
    secs = [section("최근 게시물", posts, "all.html")]
    secs += [section(name, [p for p in posts if p["category"] == key], f"category/{key}.html")
             for key, name in CATEGORIES]
    return page(SITE_NAME, "전자제품·생활용품 추천 글 모음", "".join(secs), current="home")


def all_html(posts):
    return page(f"전체 글 | {SITE_NAME}", "전체 추천 글 목록",
                f"<h1 class='title'>전체 글 <small>{len(posts)}</small></h1>{list_html(posts, '')}", current="all")


def category_html(key, posts):
    name = CAT_NAME[key]
    return page(f"{name} 추천 | {SITE_NAME}", f"{name} 추천 글 모음",
                f"<h1 class='title'>{e(name)} <small>{len(posts)}</small></h1>{list_html(posts, '../')}",
                depth=1, current=key)


def main():
    preview = "--preview" in sys.argv
    out = ROOT / ("preview" if preview else "docs")
    if out.exists():
        for sub in ("posts", "category"):
            shutil.rmtree(out / sub, ignore_errors=True)
    (out / "posts").mkdir(parents=True, exist_ok=True)
    (out / "category").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "style.css", out / "style.css")
    if (ROOT / "assets").exists():
        shutil.copytree(ROOT / "assets", out / "assets", dirs_exist_ok=True)
    (out / ".nojekyll").write_text("")

    posts = []
    for f in sorted(POSTS.glob("*.json")):
        if f.name.startswith("_") and not preview:
            continue
        p = json.loads(f.read_text(encoding="utf-8"))
        if p.get("category") not in CAT_NAME:
            raise SystemExit(f"{f.name}: category는 {list(CAT_NAME)} 중 하나여야 해요")
        (out / "posts" / f"{p['slug']}.html").write_text(post_html(p), encoding="utf-8")
        posts.append(p)
    posts.sort(key=lambda p: (p["date"], p.get("time", "")), reverse=True)
    (out / "index.html").write_text(index_html(posts), encoding="utf-8")
    (out / "all.html").write_text(all_html(posts), encoding="utf-8")
    for key, _ in CATEGORIES:
        (out / "category" / f"{key}.html").write_text(
            category_html(key, [p for p in posts if p["category"] == key]), encoding="utf-8")
    print(f"{out.name}/ 에 글 {len(posts)}개, 카테고리 {len(CATEGORIES)}개 빌드")


if __name__ == "__main__":
    main()
