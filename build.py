#!/usr/bin/env python3
"""posts/*.json 글을 docs/ 아래 HTML로 만든다. (_로 시작하는 파일은 예시라 건너뜀)

사용법:  python3 build.py            -> docs/ 에 빌드
         python3 build.py --preview  -> 예시 글(_example.json)까지 preview/ 에 빌드
"""
import html
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape as xesc

from PIL import Image

ROOT = Path(__file__).parent
POSTS = ROOT / "posts"

# ── 사이트 설정 ───────────────────────────────────────────────
SITE_NAME = "픽 감별사"
SITE_NAME_EN = "Pick Gambyeolsa"
SITE_DESC = "전자제품·생활용품·건강 제품을 공식 사양으로 따져 보고 골라 주는 추천 블로그"
HOME_TITLE = "픽 감별사 - 공식 사양으로 따져 보는 제품 추천"
LOGO = "assets/brand/logo-512.png"
OG_DEFAULT = "assets/brand/og-default.png"
THEME = "#13233a"
# 사이트 주소(끝에 / 없이). 개인 도메인을 연결하면 여기만 바꾸면 돼요.
SITE_URL = "https://pickgam.com"
CUSTOM_DOMAIN = "pickgam.com"  # GitHub Pages 개인 도메인 (docs/CNAME 자동 생성)
AUTHOR = SITE_NAME

# ── 검색엔진 인증 (값을 넣으면 모든 페이지 <head>에 자동으로 들어가요) ──
VERIFY_META = {
    "google-site-verification": "cl6kmrwsrQhIAL1yZ6pVggIY51B0X3TAD47N2pnjeFw",   # 구글 서치 콘솔 (HTML 태그 방식의 content 값)
    "naver-site-verification": "51d876ae5ac6d8b4cf99b9e9fcd0354a23783c12",    # 네이버 서치어드바이저
    "msvalidate.01": "",              # 빙 웹마스터 도구
}
# 다음 웹마스터 도구: robots.txt 인증 문자열. 검색엔진은 루트 robots.txt만 읽으므로 Jaeyeol8712.github.io 저장소의 robots.txt에도 넣을 것
DAUM_ROBOTS_LINE = ""
# 구글 태그 관리자(GTM) 컨테이너 ID. GA4 태그는 GTM 안에서 설정한다.
GTM_ID = "GTM-N2MNBJCB"
GA4_ID = "G-49JZJE1SXN"  # 구매 상자 클릭을 GA4로 직접 보냄 (페이지뷰는 GTM이 담당)

DISCLOSURE = "이 포스팅은 네이버 쇼핑 커넥트 활동의 일환으로, 판매 발생 시 수수료를 제공받습니다."
# 제휴 프로그램별 대가성 문구 (글 JSON의 program 값, 없으면 naver)
DISCLOSURES = {
    "naver": DISCLOSURE,
    "coupang": "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
}


def disclosure(p):
    return DISCLOSURES.get(p.get("program", "naver"), DISCLOSURE)


def link_host(p):
    from urllib.parse import urlparse
    return urlparse(p.get("link", "")).netloc or "naver.me"
CTA_TEXT = "제품 자세히 알아보기 >>"
# 카테고리: (글 JSON의 category 값, 화면 이름, 설명). 늘릴 때는 여기에 한 줄 추가.
CATEGORIES = [
    ("electronics", "전자제품", "세탁기·건조기·TV·청소기 등 전자제품 추천 글 모음"),
    ("living", "생활용품", "주방·욕실·수납 등 생활용품 추천 글 모음"),
    ("health", "건강", "영양제·건강관리용품 추천 글 모음 (의약품·의료 조언이 아닌 제품 정보)"),
    ("travel", "여행", "여행 상품·일정 추천 글 모음 (세부 일정과 포함 사항은 판매처 표기 기준)"),
]
CAT_NAME = {k: n for k, n, _ in CATEGORIES}
CAT_DESC = {k: d for k, _, d in CATEGORIES}
# 카테고리 페이지 맨 위 소개 (얇은 페이지 방지, 2~3문장)
CAT_INTRO = {
    "electronics": "모델 번호로 제조사 공식 사양을 찾아 용량·크기·무게·설치 조건을 표로 정리해요. 같은 시리즈 상위 모델 기능은 섞지 않고, 반입 폭이나 설치 키트처럼 놓치기 쉬운 점을 먼저 적어요.",
    "living": "주방·욕실·수납처럼 매일 쓰는 물건을 구성·크기·관리 방법 중심으로 정리해요. 판매처 표기에만 있는 정보는 그렇다고 밝혀 둬요.",
    "health": "영양제와 건강관리용품을 제품에 표시된 내용 그대로 정리해요. 효과를 단정하지 않고 섭취·사용 전 주의사항을 함께 적어요. 의약품이나 의학적 조언이 아니니 걱정되는 증상은 전문가와 상의하세요.",
    "travel": "여행 상품의 일정·포함 사항·준비할 것을 한눈에 보이게 정리해요. 세부 일정과 포함 사항은 판매처 표기 기준이고, 출발 전 판매 페이지에서 다시 확인하는 것을 권해요.",
}
DAILY_MAX = 2  # 하루에 올리는 새 글 수 상한 (AGENTS.md 9절)
DAILY_MAX_EXCEPT = {"2026-12-31": 3}  # 사용자가 허락한 날만 예외
RECENT = 5  # 홈의 각 묶음에 보여 줄 최근 글 수
ACTIVE = set()  # 글이 1개 이상 있는 카테고리만 화면에 보여 줌 (빌드 때 채움)
RSS_COUNT = 30

e = html.escape
_OUT = None  # 빌드 출력 폴더 (이미지 크기 읽기용)


def abs_url(path):
    return f"{SITE_URL}/{path.lstrip('/')}"


def img_path(p):
    """글 JSON의 image('../assets/...')를 사이트 기준 경로('assets/...')로."""
    return re.sub(r"^(\.\./)+", "", p["image"]) if p.get("image") else ""


def img_src(path):
    """SVG 사진은 캐시 우회 쿼리를 붙인다(옛 깨진 이미지 캐시 방지)."""
    return f"{path}?v=2" if str(path).endswith(".svg") else path


def img_size(rel):
    try:
        if str(rel).endswith(".svg"):
            head = (_OUT / rel).read_text(encoding="utf-8")[:300]
            m = re.search(r'width="(\d+)" height="(\d+)"', head)
            return (int(m.group(1)), int(m.group(2))) if m else None
        with Image.open(_OUT / rel) as im:
            return im.size
    except Exception:
        return None


def wh(rel):
    s = img_size(rel)
    return f" width='{s[0]}' height='{s[1]}'" if s else ""


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s)


def cta(p):
    return (
        "<div class='cta'>"
        f"<div class='cta-bar'>{e(p['product'])}</div>"
        f"<a class='cta-link' href='{e(p['link'])}' target='_blank' rel='sponsored nofollow noopener'>"
        f"<strong>{e(p.get('cta_text', CTA_TEXT))}</strong> <span>{e(p['link'])}</span></a>"
        "</div>"
    )


def card(p):
    img = (f"<img src='{e(img_src(p['image']))}' alt='{e(p['product'])}' loading='lazy'{wh(img_path(p))}>"
           if p.get("image") else "")
    return (
        f"<a class='pcard' href='{e(p['link'])}' target='_blank' rel='sponsored nofollow noopener'>"
        f"<div class='pcard-img'>{img}</div>"
        f"<div class='pcard-body'><b>{e(p['product'])}</b>"
        f"<span>{e(p.get('seller', ''))}</span><em>{e(link_host(p))}</em></div>"
        f"<span class='pcard-btn'>{'제품 자세히 보기' if p.get('program') == 'coupang' else '판매 페이지에서 확인하기'} ›</span></a>"
    )


def features(b):
    tiles = []
    for i, it in enumerate(b["items"], 1):
        visual = (
            f"<img src='{e(it['image'])}' alt='{e(it['a'] + it['b'])}' loading='lazy'>"
            if it.get("image")
            else f"<div class='ft-emoji' aria-hidden='true'>{it.get('emoji', '✨')}</div>"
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


def specs_html(p):
    sp = p.get("specs")
    if not sp:
        return ""
    rows = "".join(f"<tr><th scope='row'>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in sp["rows"])
    note = f"<p class='tbl-note'>{e(sp['note'])}</p>" if sp.get("note") else ""
    return (f"<div class='tbl specs' tabindex='0'><table><caption>{e(sp.get('caption', '한눈에 보기'))}</caption>"
            f"<tbody>{rows}</tbody></table></div>{note}")


def prepare_body(p):
    """h3에 번호를 매기고, specs가 있는데 자리 표시가 없으면 사진 바로 뒤에 넣는다."""
    body = [dict(b) if isinstance(b, dict) else b for b in p["body"]]
    if p.get("specs") and "{specs}" not in body:
        i = body.index("{photo}") + 1 if "{photo}" in body else 0
        body.insert(i, "{specs}")
    n = 0
    for b in body:
        if isinstance(b, dict) and b.get("type") == "h3":
            n += 1
            b["_n"] = n
    return body


def toc_html(body, style="list"):
    hs = [b for b in body if isinstance(b, dict) and b.get("type") == "h3"]
    if len(hs) < 3 or style == "none":
        return ""
    if style == "chips":
        items = "".join(f"<a href='#s{b['_n']}'>{e(b['text'])}</a>" for b in hs)
        return f"<nav class='toc-chips' aria-label='목차'>{items}</nav>"
    items = "".join(f"<li><a href='#s{b['_n']}'><span>{b['_n']:02d}</span>{e(b['text'])}</a></li>" for b in hs)
    return f"<nav class='toc' aria-label='목차'><b>이 글의 순서</b><ol>{items}</ol></nav>"


def block(b, p):
    if isinstance(b, str):
        if b == "{cta}":
            return f"<div class='cta-box'>{cta(p)}{card(p)}</div>"
        if b == "{specs}":
            return specs_html(p)
        if b == "{photo}":
            if not p.get("image"):
                return ""
            return (f"<figure class='hero'><img src='{e(img_src(p['image']))}' alt='{e(p['product'])}'"
                    f" fetchpriority='high'{wh(img_path(p))}><figcaption>{e(p['product'])}</figcaption></figure>")
        return f"<p>{b}</p>"
    t = b["type"]
    if t == "h3":
        n = b.get("_n", 0)
        return (f"<h3 class='sub' id='s{n}'><span class='sub-no'>{n:02d}</span>{e(b['text'])}</h3>")
    if t == "features":
        return features(b)
    if t == "table":
        head = "".join(f"<th scope='col'>{e(h)}</th>" for h in b["head"])
        rows = "".join("<tr>" + "".join(
            (f"<th scope='row'>{e(c)}</th>" if i == 0 else f"<td>{e(c)}</td>") for i, c in enumerate(r)) + "</tr>"
            for r in b["rows"])
        cap = f"<caption>{e(b['caption'])}</caption>" if b.get("caption") else ""
        note = f"<p class='tbl-note'>{e(b['note'])}</p>" if b.get("note") else ""
        wide = " wide" if len(b["head"]) >= 5 else ""
        return f"<div class='tbl{wide}' tabindex='0'><table>{cap}<thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>{note}"
    if t == "checklist":
        items = "".join(f"<li><b>{e(a)}</b><span>{e(d)}</span></li>" for a, d in b["items"])
        ttl = b.get("title", "사기 전에 확인할 점")
        return f"<section class='chk'>" + (f"<h4>{e(ttl)}</h4>" if ttl else "") + f"<ol>{items}</ol></section>"
    if t == "qa":
        items = "".join(f"<details class='qa-item'{' open' if i == 0 else ''}><summary>Q. {e(q)}</summary><p>{e(a)}</p></details>"
                        for i, (q, a) in enumerate(b["items"]))
        ttl = b.get("title", "자주 묻는 질문")
        return f"<section class='qa'>" + (f"<h4>{e(ttl)}</h4>" if ttl else "") + f"{items}</section>"
    if t == "why":
        items = "".join(f"<li><span class='why-no'>{i:02d}</span><div><b>{e(h)}</b><p>{e(d)}</p></div></li>"
                        for i, (h, d) in enumerate(b["items"], 1))
        kick = f"<p class='why-kick'>{e(b['kicker'])}</p>" if b.get("kicker") else ""
        return f"<section class='why'>{kick}<h3 class='why-title'>{e(b['title'])}</h3><ol>{items}</ol></section>"
    if t == "calc":
        # 직접 해 보는 도구(AEO/GEO 클릭 유도): 숫자를 넣으면 기준과 비교해 결과를 보여 줌
        # inputs: [{"label","unit","need": 기준값, "op": ">=" 또는 "<="}]
        rows = "".join(
            f"<label class='calc-row'><span>{e(x['label'])}</span>"
            f"<input type='number' inputmode='decimal' data-need='{e(str(x['need']))}' data-op='{e(x.get('op', '>='))}' "
            f"data-label='{e(x['label'])}' data-unit='{e(x.get('unit', ''))}' aria-label='{e(x['label'])}'>"
            f"<em>{e(x.get('unit', ''))}</em><small>기준 {e(x.get('op', '>=').replace('>=', '≥ ').replace('<=', '≤ '))}{e(str(x['need']))}{e(x.get('unit', ''))}</small></label>"
            for x in b["inputs"])
        return (f"<section class='calc' data-ok='{e(b.get('ok', '모든 기준을 충족해요.'))}'>"
                f"<p class='calc-kick'>{e(SITE_NAME)} 직접 확인</p><h3 class='calc-title'>{e(b['title'])}</h3>"
                f"<p class='calc-desc'>{e(b.get('desc', '우리 집 숫자를 넣어 보세요.'))}</p>{rows}"
                f"<button type='button' class='calc-btn'>확인하기</button><p class='calc-out' role='status'></p>"
                f"<p class='calc-note'>{e(b.get('note', '공식 사양 기준이며, 실제 설치 가능 여부는 설치 기사 확인이 필요해요.'))}</p></section>")
    if t == "tip":
        return f"<aside class='tip tip-{e(b.get('color', 'blue'))}'><span aria-hidden='true'>{b.get('emoji', '💡')}</span><p>{b['text']}</p></aside>"
    if t == "fit":
        yes = "".join(f"<li>{e(x)}</li>" for x in b["yes"])
        no = "".join(f"<li>{e(x)}</li>" for x in b["no"])
        return (f"<section class='fit'><div class='fit-y'><h4>이런 분께 잘 맞아요</h4><ul>{yes}</ul></div>"
                f"<div class='fit-n'><h4>다시 생각해 볼 분</h4><ul>{no}</ul></div></section>")
    if t == "img":
        cap = f"<figcaption>{e(b['caption'])}</figcaption>" if b.get("caption") else ""
        rel = re.sub(r"^(\.\./)+", "", b["src"])
        return f"<figure><img src='{e(b['src'])}' alt='{e(b['alt'])}' loading='lazy'{wh(rel)}>{cap}</figure>"
    raise ValueError(f"모르는 블록: {t}")


def nav(up, current=None):
    links = ([("index.html", "홈", "home")]
             + [(f"category/{k}.html", n, k) for k, n, _ in CATEGORIES if k in ACTIVE]
             + [("all.html", "전체 글", "all")])
    return "<nav class='cats' aria-label='카테고리'>" + "".join(
        f"<a href='{up}{href}'" + (" class='on' aria-current='page'" if key == current else "") + f">{e(name)}</a>"
        for href, name, key in links
    ) + "</nav>"


def jsonld(obj):
    return ("<script type='application/ld+json'>"
            + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
            + "</script>")


def breadcrumb(items):
    """items: [(이름, 절대 URL)]"""
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u}
                                for i, (n, u) in enumerate(items, 1)]}


def org():
    return {"@type": "Organization", "name": SITE_NAME, "alternateName": SITE_NAME_EN, "url": f"{SITE_URL}/",
            "logo": {"@type": "ImageObject", "url": abs_url(LOGO), "width": 512, "height": 512}}


def page(title, desc, body, path, depth=0, current="__none__", og_type="website",
         og_image=None, extra_head="", ld=(), og_title=None):
    up = "../" * depth
    og_title = og_title or title
    og_image = og_image or OG_DEFAULT
    cover = hero_html() if current == "home" else ""
    url = abs_url(path) if path != "index.html" else f"{SITE_URL}/"
    verify = "".join(f'<meta name="{k}" content="{e(v)}">' for k, v in VERIFY_META.items() if v)
    img = ""
    if og_image:
        size = img_size(og_image)
        img = (f'<meta property="og:image" content="{abs_url(og_image)}">'
               + (f'<meta property="og:image:width" content="{size[0]}"><meta property="og:image:height" content="{size[1]}">' if size else "")
               + f'<meta name="twitter:image" content="{abs_url(og_image)}">')
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
{gtm_head()}
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="author" content="{e(AUTHOR)}">
<meta name="application-name" content="{e(SITE_NAME)}">
<meta name="theme-color" content="{THEME}">
<link rel="icon" type="image/png" sizes="32x32" href="{SITE_URL}/assets/brand/favicon-32.png">
<link rel="icon" type="image/png" sizes="48x48" href="{SITE_URL}/assets/brand/favicon-48.png">
<link rel="apple-touch-icon" href="{SITE_URL}/assets/brand/apple-touch-icon.png">
<link rel="manifest" href="{SITE_URL}/site.webmanifest">
{verify}
<meta property="og:locale" content="ko_KR">
<meta property="og:site_name" content="{e(SITE_NAME)}">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{e(og_title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image:alt" content="{e(og_title)}">
{img}
<meta name="twitter:card" content="{'summary_large_image' if og_image else 'summary'}">
<meta name="twitter:title" content="{e(og_title)}">
<meta name="twitter:description" content="{e(desc)}">
{extra_head}
<link rel="alternate" type="application/rss+xml" title="{e(SITE_NAME)}" href="{SITE_URL}/rss.xml">
<link rel="stylesheet" href="{up}style.css?v=20270101b">
{''.join(jsonld(x) for x in ld)}
</head>
<body class="{'home' if current == 'home' else 'sub'}">{gtm_body()}<header class="top">{cover if current == 'home' else f'<a class="logo" href="{up}index.html"><img src="{SITE_URL}/assets/brand/favicon-48.png" alt="" width="24" height="24">{SITE_NAME}</a>'}<div class="navrow">{nav(up, current)}<div class="navr"><a href="{up}rss.xml">RSS</a><span>|</span><a href="{up}sitemap.xml">사이트맵</a></div></div></header>
<main>{body}</main>
{CALC_JS if "class='calc'" in body else ""}<footer class="foot">© {SITE_NAME} · <a href="{up}editorial.html">작성 기준</a> · <a href="{up}privacy.html">개인정보 처리 안내</a> · <a href="{up}rss.xml">RSS</a></footer></body></html>"""


def og_image(p):
    """제품 사진을 흰 배경 1200x630에 맞춰 공유 미리보기 이미지(og.jpg)로 만든다."""
    src = img_path(p)
    if not src:
        return None
    if src.endswith(".svg"):
        # 뮤즈 게시 예외: base64 임베드 SVG 사진이면 미리 만들어 둔 og.svg를 쓴다.
        og_svg = f"assets/{p['slug']}/og.svg"
        return og_svg if (_OUT / og_svg).exists() else src
    rel = f"assets/{p['slug']}/og.jpg"
    try:
        with Image.open(_OUT / src) as im:
            im = im.convert("RGB")
            im.thumbnail((1100, 570))
            bg = Image.new("RGB", (1200, 630), (255, 255, 255))
            bg.paste(im, ((1200 - im.width) // 2, (630 - im.height) // 2))
            bg.save(_OUT / rel, quality=85)
        return rel
    except Exception:
        return src


def answer_html(p):
    """AEO: 글 맨 위 즉답 요약(answer) + 핵심 3줄(facts)."""
    if not p.get("answer"):
        return ""
    facts = "".join(f"<li>{e(f)}</li>" for f in p.get("facts", []))
    st = p.get("look", {}).get("answer", "box")
    label = {"box": "한 줄 답", "card": "먼저 결론", "line": "짧게 답하면"}.get(st, "한 줄 답")
    return (f"<div class='answer answer-{e(st)}'><p class='answer-q'>{label}</p><p class='answer-a'>{e(p['answer'])}</p>"
            + (f"<ul>{facts}</ul>" if facts else "") + "</div>")


def sources_html(p):
    """GEO: 근거 자료(1차 출처) 목록과 확인 날짜."""
    src = p.get("sources", [])
    if not src:
        return ""
    li = "".join(f"<li><a href='{e(u)}' target='_blank' rel='noopener'>{e(n)}</a></li>" for n, u in src)
    when = p.get("checked", p.get("updated", p["date"]))
    return (f"<div class='sources'><h3 class='src-h'>이 글의 근거 자료</h3><ul>{li}</ul>"
            f"<p>사양은 {e(when)}에 위 공식 자료로 확인했어요. 글쓴이는 제품을 직접 써 보지 않았고, "
            f"<a href='../editorial.html'>작성 기준</a>에 따라 정리했어요.</p></div>")


def post_html(p):
    blocks = prepare_body(p)
    body = "".join(block(b, p) for b in blocks)
    look = p.get("look", {})
    toc = toc_html(blocks, look.get("toc", "list"))
    cat = p["category"]
    updated = p.get("updated", p["date"])
    date_line = e(p["date"]) + (f" · 수정 {e(updated)}" if updated != p["date"] else "")
    art = (
        "<article class='post'>"
        f"<a class='cat-label' href='../category/{e(cat)}.html'>{e(CAT_NAME[cat])}</a>"
        f"<h1 class='title'>{e(p['title'])}</h1>"
        f"<div class='meta'><time datetime='{e(p['date'])}'>{date_line}</time></div>"
        f"<div class='notice'>“{disclosure(p)}”</div>"
        f"<h2 class='headline'>{e(p.get('headline', p['title']))}</h2>"
        + answer_html(p) +
        f"{toc}{body}" + sources_html(p) +
        f"<div class='notice end'>{disclosure(p)}</div>"
        "</article>"
    )
    path = f"posts/{p['slug']}.html"
    url = abs_url(path)
    im = img_path(p)
    ld_post = {
        "@context": "https://schema.org", "@type": "BlogPosting",
        "headline": p["title"], "description": p.get("desc", ""),
        "datePublished": p["date"], "dateModified": updated,
        "inLanguage": "ko-KR", "articleSection": CAT_NAME[cat],
        "keywords": ", ".join([p.get("keyword", "")] + p.get("sub_keywords", [])).strip(", "),
        "mainEntityOfPage": {"@type": "WebPage", "@id": url}, "url": url,
        "author": {"@type": "Organization", "name": AUTHOR, "url": f"{SITE_URL}/"},
        "publisher": org(),
    }
    if p.get("product"):
        thing = {"@type": "Thing", "name": p["product"]}
        if p.get("brand"):
            thing["brand"] = {"@type": "Brand", "name": p["brand"]}
        if p.get("model"):
            thing["identifier"] = p["model"]
        ld_post["about"] = thing
    if p.get("answer"):
        ld_post["abstract"] = p["answer"]
    if p.get("sources"):
        ld_post["citation"] = [{"@type": "CreativeWork", "name": n, "url": u} for n, u in p["sources"]]
    if im:
        ld_post["image"] = abs_url(im)
    crumbs = breadcrumb([("홈", f"{SITE_URL}/"), (CAT_NAME[cat], abs_url(f"category/{cat}.html")), (p["title"], url)])
    qas = [qa for b in p["body"] if isinstance(b, dict) and b.get("type") == "qa" for qa in b["items"]]
    extra_ld = ()
    if qas:
        extra_ld = ({"@context": "https://schema.org", "@type": "FAQPage",
                     "mainEntity": [{"@type": "Question", "name": q,
                                     "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qas]},)
    extra = (f'<meta property="article:published_time" content="{e(p["date"])}">'
             f'<meta property="article:modified_time" content="{e(updated)}">'
             f'<meta property="article:section" content="{e(CAT_NAME[cat])}">')
    return page(f"{p['title']} | {SITE_NAME}", p.get("desc", ""), art, path, depth=1, current=cat, og_type="article", og_title=p["title"],
                og_image=og_image(p), extra_head=extra, ld=(ld_post, crumbs) + extra_ld)


# 홈 첫 장면(2027-01-01 대표 확정 시안): 제품을 실제 크기 비율대로 세운다. (slug, 이름, 사진, 폭, 높이, 깊이 mm) — 글의 specs와 같은 값만 쓴다
HERO = [("s836mrq112", "LG 디오스 832L", "assets/home/s836mrq112.jpg", 913, 1790, 913),
        ("wd80h25bhy", "비스포크 AI 콤보", "assets/home/wd80h25bhy.jpg", 686, 1110, 875)]


def hero_html():
    cm = lambda mm: f"{mm / 10:g}cm"
    items = "".join(
        f"<a class='hm-it' href='posts/{s}.html' style='--w:{w};--h:{h}'>"
        f"<span class='hm-box'><span class='hm-v'><b><span class='sr-only'>높이 </span>{cm(h)}</b></span>"
        f"<img src='{img}' alt=''{wh(img)}></span>"
        f"<span class='hm-cap'><b>{e(n)}</b>폭 {cm(w)}<br>깊이 {cm(d)}</span></a>"
        for s, n, img, w, h, d in HERO)
    return (f"<div class='hm'><div class='hm-in'><div class='hm-bar'><h1><a href='{SITE_URL}/'>"
            f"<img src='{SITE_URL}/assets/brand/logo-512.png' alt='' width='32' height='32'>{e(SITE_NAME)}</a></h1>"
            "<a class='hm-s' href='#q' aria-label='글 검색'><svg width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='currentColor' stroke-width='2.6' stroke-linecap='round' aria-hidden='true'><circle cx='10.5' cy='10.5' r='7'/><path d='M16 16l5.5 5.5'/></svg></a></div>"
            f"<div class='hm-txt'><p class='hm-h'>사기 전에<br>우리 집부터 재세요</p><p class='hm-d'>{e(SITE_DESC)}</p></div>"
            f"<div class='hm-line'>{items}</div></div></div>"
            "<a class='hm-go' href='category/electronics.html'><span>전자제품 모두 보기<svg width='11' height='18' viewBox='0 0 11 18' fill='none' stroke='currentColor' stroke-width='3' stroke-linecap='round' aria-hidden='true'><path d='M2 2l7 7-7 7'/></svg></span></a>")


def num_list(posts):
    """홈 '새 글': 제품마다 숫자 하나를 크게. 글 JSON의 home(name·num·unit·label)이 없으면 이름만 보인다."""
    out = []
    for p in posts:
        h = p.get("home") or {}
        pic = f"<img src='{e(img_src(img_path(p)))}' alt='' loading='lazy' width='76' height='76'>" if p.get("image") else "<span></span>"
        num = (f"<span class='hm-n'><i>{e(h['num'])}</i><em>{e(h.get('unit', ''))}</em><small>{e(h.get('label', ''))}</small></span>"
               if h.get("num") else "")
        out.append(f"<li><a href='posts/{e(p['slug'])}.html'>{pic}<span class='hm-t'><b>{e(h.get('name') or p['product'])}</b>"
                   f"<small>{e(p.get('model') or kdate(p['date']))}</small></span>{num}</a></li>")
    return f"<ul class='hm-list'>{''.join(out)}</ul>"


def list_html(posts, up):
    if not posts:
        return "<p class='empty'>아직 글이 없어요.</p>"
    items = "".join(
        f"<li><a href='{up}posts/{e(p['slug'])}.html'>"
        + (f"<img src='{up}{e(img_src(img_path(p)))}' alt='{e(p['product'])}' loading='lazy' width='84' height='84'>" if p.get("image") else "")
        + f"<div><em>{e(CAT_NAME[p['category']])}</em><b>{e(p['title'])}</b><span>{e(p['date'])}</span></div></a></li>"
        for p in posts
    )
    return f"<ul class='list'>{items}</ul>"


def section(title, posts, more_href):
    more = (f"<a class='more' href='{more_href}'>전체보기 ({len(posts)}) ›</a>" if posts else "")
    return (f"<section class='sec'><div class='sec-head'><h2>{e(title)}</h2>{more}</div>"
            f"{list_html(posts[:RECENT], '')}</section>")


def item_list(posts):
    return {"@context": "https://schema.org", "@type": "ItemList",
            "itemListElement": [{"@type": "ListItem", "position": i, "url": abs_url(f"posts/{p['slug']}.html"),
                                 "name": p["title"]} for i, p in enumerate(posts, 1)]}


def kdate(d):
    y, m, dd = d.split("-")
    return f"{y}. {int(m)}. {int(dd)}."


def profile(posts):
    counts = "".join(f"<li><a href='category/{k}.html'>{e(n)}</a> <b>{sum(p['category'] == k for p in posts)}</b> 개</li>"
                     for k, n, _ in CATEGORIES if k in ACTIVE)
    return f"""<section class='side'>
<div class='prof'><div class='avatar'><img src='assets/brand/logo-512.png' alt='{e(SITE_NAME)} 로고' width='160' height='160'></div>
<b>{e(SITE_NAME)}</b><span>{e(SITE_DESC)}</span></div>
<div class='act'><h2>활동정보</h2><ul><li>전체 글 <b>{len(posts)}</b> 개</li>{counts}</ul></div>
<div class='tools'><div class='feeds'><a href='rss.xml'>RSS 2.0</a><span>|</span><a href='sitemap.xml'>사이트맵</a></div>
<form class='search' role='search' onsubmit='return false'>
<input id='q' type='search' placeholder='글 검색' aria-label='글 검색' autocomplete='off'>
<span class='search-ico' aria-hidden='true'>⌕</span><ul id='qres'></ul></form></div>
</section>
<script>
(()=>{{const q=document.getElementById('q'),r=document.getElementById('qres');let data=null;
q.addEventListener('input',async()=>{{const v=q.value.trim().toLowerCase();
if(!v){{r.innerHTML='';return}}
if(!data){{try{{data=await (await fetch('search.json')).json()}}catch(_){{data=[]}}}}
const hit=data.filter(d=>(d.t+' '+d.k+' '+d.c).toLowerCase().includes(v)).slice(0,8);
r.innerHTML=hit.length?hit.map(d=>`<li><a href="${{d.u}}">${{d.t.replace(/</g,'&lt;')}}</a></li>`).join(''):'<li class="none">검색 결과가 없어요</li>'}})}})();
</script>"""


def search_json(posts):
    return json.dumps([{"t": p["title"], "k": p.get("keyword", ""), "c": CAT_NAME[p["category"]],
                        "u": f"posts/{p['slug']}.html"} for p in posts], ensure_ascii=False)


def index_html(posts):
    secs = ["<h2 class='sr-only'>최근 글</h2>", num_list(posts[:6])]
    secs += [section(name, [p for p in posts if p["category"] == key], f"category/{key}.html")
             for key, name, _ in CATEGORIES if key in ACTIVE]
    secs.append(profile(posts))
    site = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "alternateName": SITE_NAME_EN,
            "url": f"{SITE_URL}/", "inLanguage": "ko-KR", "description": SITE_DESC, "publisher": org()}
    organization = {"@context": "https://schema.org", **org()}
    return page(HOME_TITLE, SITE_DESC, "".join(secs), "index.html", current="home", og_image=OG_DEFAULT,
                og_title=SITE_NAME, extra_head='<link rel="preload" href="assets/fonts/black-han-sans-sub.woff2" as="font" type="font/woff2" crossorigin>', ld=(site, organization, item_list(posts[:RECENT])))


def all_html(posts):
    return page(f"전체 글 | {SITE_NAME}", f"{SITE_NAME}의 전체 추천 글 목록",
                f"<h1 class='title'>전체 글 <small>{len(posts)}</small></h1>{list_html(posts, '')}",
                "all.html", current="all",
                ld=(breadcrumb([("홈", f"{SITE_URL}/"), ("전체 글", abs_url("all.html"))]), item_list(posts)))


def category_html(key, posts):
    name = CAT_NAME[key]
    path = f"category/{key}.html"
    coll = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{name} 추천",
            "description": CAT_DESC[key], "url": abs_url(path), "inLanguage": "ko-KR"}
    return page(f"{name} 추천 | {SITE_NAME}", CAT_DESC[key],
                f"<h1 class='title'>{e(name)} <small>{len(posts)}</small></h1>"
                f"<p class='cat-intro'>{e(CAT_INTRO.get(key, CAT_DESC[key]))}</p>{list_html(posts, '../')}",
                path, depth=1, current=key,
                ld=(coll, breadcrumb([("홈", f"{SITE_URL}/"), (name, abs_url(path))]), item_list(posts)))


def notfound_html():
    body = (f"<h1 class='title'>페이지를 찾을 수 없어요</h1>"
            f"<p class='empty'>주소가 바뀌었거나 삭제된 글이에요. <a href='{SITE_URL}/'>홈으로 가기</a></p>")
    html_ = page(f"페이지를 찾을 수 없어요 | {SITE_NAME}", SITE_DESC, body, "404.html")
    # 404는 검색 결과에 나오지 않게, 경로는 절대 주소로
    return (html_.replace('<meta name="robots" content="index,follow,max-image-preview:large">',
                          '<meta name="robots" content="noindex">')
                 .replace('href="style.css?v=20270101b"', f'href="{SITE_URL}/style.css?v=20270101b"')
                 .replace("href='index.html'", f"href='{SITE_URL}/'")
                 .replace("href='category/", f"href='{SITE_URL}/category/")
                 .replace("href='all.html'", f"href='{SITE_URL}/all.html'")
                 .replace('href="index.html"', f'href="{SITE_URL}/"')
                 .replace('href="rss.xml"', f'href="{SITE_URL}/rss.xml"'))


def sitemap_xml(posts):
    today = date.today().isoformat()
    latest = max([p.get("updated", p["date"]) for p in posts], default=today)
    urls = [(f"{SITE_URL}/", latest), (abs_url("all.html"), latest), (abs_url("editorial.html"), "2026-12-31")]
    for key, _, _ in CATEGORIES:
        cp = [p for p in posts if p["category"] == key]
        if not cp:
            continue  # 글 없는 카테고리는 검색엔진에 제출하지 않음
        urls.append((abs_url(f"category/{key}.html"), max([p.get("updated", p["date"]) for p in cp], default=latest)))
    rows = []
    for u, lm in urls:
        rows.append(f"<url><loc>{xesc(u)}</loc><lastmod>{lm}</lastmod></url>")
    for p in posts:
        im = img_path(p)
        img = (f"<image:image><image:loc>{xesc(abs_url(im))}</image:loc></image:image>" if im else "")
        rows.append(f"<url><loc>{xesc(abs_url(f'posts/{p['slug']}.html'))}</loc>"
                    f"<lastmod>{p.get('updated', p['date'])}</lastmod>{img}</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
            + "\n".join(rows) + "\n</urlset>\n")


def rfc822(d):
    from email.utils import format_datetime
    from datetime import datetime, timezone, timedelta
    y, m, dd = map(int, d.split("-"))
    return format_datetime(datetime(y, m, dd, 9, 0, tzinfo=timezone(timedelta(hours=9))))


def rss_xml(posts):
    items = []
    for p in posts[:RSS_COUNT]:
        url = abs_url(f"posts/{p['slug']}.html")
        text = " ".join(strip_tags(b) for b in p["body"] if isinstance(b, str) and not b.startswith("{"))
        items.append(
            f"<item><title>{xesc(p['title'])}</title><link>{xesc(url)}</link>"
            f"<guid isPermaLink='true'>{xesc(url)}</guid><category>{xesc(CAT_NAME[p['category']])}</category>"
            f"<pubDate>{rfc822(p['date'])}</pubDate>"
            f"<description>{xesc(p.get('desc') or text[:300])}</description></item>")
    last = rfc822(max([p.get("updated", p["date"]) for p in posts], default=date.today().isoformat()))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" '
            'xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>{xesc(SITE_NAME)}</title><link>{SITE_URL}/</link>"
            f"<description>{xesc(SITE_DESC)}</description><language>ko</language>"
            f"<lastBuildDate>{last}</lastBuildDate>"
            f"<atom:link href='{SITE_URL}/rss.xml' rel='self' type='application/rss+xml'/>"
            + "".join(items) + "</channel></rss>\n")


def robots_txt():
    lines = ["User-agent: *", "Allow: /", "", f"Sitemap: {SITE_URL}/sitemap.xml"]
    if DAUM_ROBOTS_LINE:
        lines += ["", DAUM_ROBOTS_LINE]
    return "\n".join(lines) + "\n"


def similarity_gate():
    """유사문서 방지: 글끼리 겹치면 빌드를 멈춘다. (--force 로만 건너뜀)"""
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "check_similar.py")], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout)
        raise SystemExit("⚠️ 유사문서 검사 실패: 위 문장을 고친 뒤 다시 빌드하세요. (AGENTS.md 5절)")


def gtm_head():
    if not GTM_ID:
        return ""
    return ("<script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':new Date().getTime(),event:'gtm.js'});"
            "var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;"
            "j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);"
            f"}})(window,document,'script','dataLayer','{GTM_ID}');</script>"
            # 구매 링크 클릭을 dataLayer 이벤트(affiliate_click)로 보냄 → GTM에서 GA4 이벤트로 연결
            "<script>document.addEventListener('click',function(ev){var t=ev.target;var box=t.closest&&t.closest('.cta-box');"
            "if(!box)return;var a=t.closest('a[rel~=sponsored]');if(!a)return;"
            "var pl=a.classList.contains('cta-link')?'red_link':t.closest('.pcard-btn')?'button':t.closest('.pcard-img')?'image':'card_text';"
            "var all=[].slice.call(document.querySelectorAll('.cta-box'));"
            "var d={link_url:a.href,link_place:pl,cta_index:all.indexOf(box)+1,page_slug:location.pathname};"
            "var ev=/coupang\\.com/.test(a.href)?'coupang_click':'affiliate_click';"
            "window.dataLayer=window.dataLayer||[];dataLayer.push(Object.assign({event:ev},d));"
            "if(window.gtag)gtag('event',ev,Object.assign({transport_type:'beacon'},d));},true);</script>"
            # GA4 직접 연결: 페이지뷰는 보내지 않음(GTM의 GA4 태그가 이미 보냄 → 중복 방지)
            + (f"<script async src='https://www.googletagmanager.com/gtag/js?id={GA4_ID}'></script>"
               "<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}"
               f"gtag('js',new Date());gtag('config','{GA4_ID}',{{send_page_view:false}});</script>" if GA4_ID else ""))


CALC_JS = ("<script>document.addEventListener('click',function(ev){var b=ev.target.closest&&ev.target.closest('.calc-btn');if(!b)return;"
 "var box=b.closest('.calc'),out=box.querySelector('.calc-out'),bad=[],miss=0;"
 "box.querySelectorAll('input').forEach(function(i){var v=parseFloat(i.value),n=parseFloat(i.dataset.need);"
 "if(isNaN(v)){miss++;return}var ok=i.dataset.op==='<='?v<=n:v>=n;if(!ok)bad.push(i.dataset.label+' '+v+i.dataset.unit+' (기준 '+n+i.dataset.unit+')')});"
 "if(miss){out.textContent='숫자를 모두 넣어 주세요.';out.className='calc-out';return}"
 "if(bad.length){out.textContent='확인이 필요해요: '+bad.join(', ');out.className='calc-out calc-ng'}"
 "else{out.textContent=box.dataset.ok;out.className='calc-out calc-ok'}"
 "window.dataLayer=window.dataLayer||[];dataLayer.push({event:'tool_use',tool_result:bad.length?'ng':'ok',page_slug:location.pathname});"
 "if(window.gtag)gtag('event','tool_use',{tool_result:bad.length?'ng':'ok',page_slug:location.pathname});});</script>")


def gtm_body():
    if not GTM_ID:
        return ""
    return (f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={GTM_ID}" height="0" width="0" '
            'style="display:none;visibility:hidden"></iframe></noscript>')


def editorial_html():
    body = f"""<article class='post'><h1 class='title'>작성 기준</h1>
<p>{SITE_NAME}는 네이버 쇼핑 커넥트·쿠팡 파트너스 제휴 링크로 제품을 소개하는 블로그예요. 링크로 구매가 이뤄지면 수수료를 제공받습니다.</p>
<h3 class='sub' id='e1'><span class='sub-no'>01</span>사실은 1차 출처로만</h3>
<p>용량·크기·무게·기능·출시 시기는 제조사 공식 페이지와 보도자료에서 확인한 값만 써요. 공식 자료가 없는 정보는 '판매처 표기 기준'이라고 밝혀요. 글마다 맨 끝에 근거 자료 링크와 확인한 날짜를 남겨요.</p>
<h3 class='sub' id='e2'><span class='sub-no'>02</span>쓰지 않는 것</h3>
<p>글쓴이는 소개하는 제품을 직접 써 보지 않았어요. 그래서 사용 후기, 별점, 체감 표현을 쓰지 않아요. 바뀌는 가격·할인과 조건이 긴 시험 수치(% 살균 등), '최고·1위' 같은 표현도 쓰지 않아요.</p>
<h3 class='sub' id='e3'><span class='sub-no'>03</span>건강 제품</h3>
<p>영양제·건강관리용품은 제품에 표시된 내용만 옮기고 효과를 단정하지 않아요. 의학적 조언이 아니며, 걱정되는 증상은 의사·약사와 상의하세요.</p>
<h3 class='sub' id='e4'><span class='sub-no'>04</span>고치는 방법</h3>
<p>사양이 바뀌거나 틀린 점을 찾으면 글을 고치고 수정일을 표시해요.</p></article>"""
    return page(f"작성 기준 | {SITE_NAME}", f"{SITE_NAME}가 제품 정보를 확인하고 정리하는 기준", body, "editorial.html")


def llms_txt(posts):
    lines = [f"# {SITE_NAME}", "", f"> {SITE_DESC}", "",
             "제조사 공식 사양을 근거로 제품을 정리하는 제휴(네이버 쇼핑 커넥트) 추천 블로그. 사용 후기가 아니라 사양·설치 조건·구매 전 확인점을 다룬다.", "",
             f"- [작성 기준]({SITE_URL}/editorial.html)", "", "## 글"]
    for p in posts:
        lines.append(f"- [{p['title']}]({abs_url('posts/' + p['slug'] + '.html')}): {p.get('answer') or p.get('desc', '')}")
    return "\n".join(lines) + "\n"


def privacy_html():
    body = f"""<article class='post'><h1 class='title'>개인정보 처리 안내</h1>
<p>{SITE_NAME}(pickgam.com)는 회원가입이나 댓글 기능이 없고, 이름·연락처 같은 개인정보를 직접 받지 않아요.</p>
<h3 class='sub' id='s1'><span class='sub-no'>01</span>방문 통계</h3>
<p>사이트 개선을 위해 구글 애널리틱스(구글 태그 관리자 포함)로 방문 페이지, 머문 시간, 유입 경로, 기기·브라우저 종류, 구매 링크 클릭 같은 익명 통계를 모아요. 이 과정에서 쿠키가 쓰일 수 있고, 브라우저 설정에서 쿠키를 막거나 지울 수 있어요.</p>
<h3 class='sub' id='s2'><span class='sub-no'>02</span>제휴 링크</h3>
<p>글 안의 구매 링크는 네이버 쇼핑 커넥트·쿠팡 파트너스 제휴 링크예요. 링크를 누르면 네이버·쿠팡 등 판매처로 이동하고, 그 뒤의 정보 처리는 판매처의 개인정보 처리방침을 따라요. 링크로 구매가 이뤄지면 수수료를 제공받습니다.</p>
<h3 class='sub' id='s3'><span class='sub-no'>03</span>문의</h3>
<p>궁금한 점은 블로그 운영자에게 문의해 주세요.</p>
<p class='meta'>시행일: 2026-12-30</p></article>"""
    return page(f"개인정보 처리 안내 | {SITE_NAME}", f"{SITE_NAME} 개인정보 처리 안내", body, "privacy.html")


def legal_gate():
    """법률 점검: 새 글에 ⛔가 있으면 빌드를 멈춘다. (AGENTS.md 14절, --force 로 건너뛰지 않음)"""
    import legal_check
    stop = []
    for f in sorted(POSTS.glob("*.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        if f.name.startswith("_") or p.get("date", "") < "2027-01-01":
            continue
        rows = legal_check.check(f)
        stop += [f"  {f.stem} {r[1]}: {r[2]} → {r[3]}" for r in rows if r[0] == "⛔"]
    if stop:
        sys.exit("⛔ 법률 점검에서 멈춤 (고친 뒤 다시 빌드, AGENTS.md 14절)\n" + "\n".join(stop))


def main():
    global _OUT
    preview = "--preview" in sys.argv
    if not preview and "--force" not in sys.argv:
        similarity_gate()
    if not preview:
        legal_gate()
    out = _OUT = ROOT / ("preview" if preview else "docs")
    if out.exists():
        for sub in ("posts", "category"):
            shutil.rmtree(out / sub, ignore_errors=True)
    (out / "posts").mkdir(parents=True, exist_ok=True)
    (out / "category").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "style.css", out / "style.css")
    if (ROOT / "assets").exists():
        shutil.copytree(ROOT / "assets", out / "assets", dirs_exist_ok=True)
    (out / ".nojekyll").write_text("")
    if not preview and CUSTOM_DOMAIN:
        (out / "CNAME").write_text(CUSTOM_DOMAIN + "\n")

    posts = []
    for f in sorted(POSTS.glob("*.json")):
        if f.name.startswith("_") and not preview:
            continue
        p = json.loads(f.read_text(encoding="utf-8"))
        if p.get("category") not in CAT_NAME:
            raise SystemExit(f"{f.name}: category는 {list(CAT_NAME)} 중 하나여야 해요")
        posts.append(p)
    posts.sort(key=lambda p: (p["date"], p.get("time", "")), reverse=True)
    # 발행 속도 제한: 2026-12-31부터 하루 최대 DAILY_MAX개 (몰아 올리기 방지)
    from collections import Counter
    over = {d: n for d, n in Counter(p["date"] for p in posts).items() if d >= "2026-12-31" and n > DAILY_MAX_EXCEPT.get(d, 3 if d >= "2027-01-01" else DAILY_MAX)}
    if over and "--force" not in sys.argv:
        sys.exit(f"⛔ 하루 {DAILY_MAX}개 초과: {over} → 남는 글의 date를 다음 날로 미뤄 주세요 (AGENTS.md 9절)")
    ACTIVE.update(p["category"] for p in posts)

    w = lambda rel, s: (out / rel).write_text(s, encoding="utf-8")
    for p in posts:
        w(f"posts/{p['slug']}.html", post_html(p))
    for p in posts[:6]:
        if not (p.get("home") or {}).get("num"):
            print(f"⚠️ {p['slug']}: home(첫 화면 숫자)이 없어요 → AGENTS.md 6절 표의 home 줄대로 넣어 주세요")
    w("index.html", index_html(posts))
    w("all.html", all_html(posts))
    for key, _, _ in CATEGORIES:
        if key in ACTIVE:
            w(f"category/{key}.html", category_html(key, [p for p in posts if p["category"] == key]))
    w("404.html", notfound_html())
    w("privacy.html", privacy_html())
    w("editorial.html", editorial_html())
    w("llms.txt", llms_txt(posts))
    w("sitemap.xml", sitemap_xml(posts))
    # 사이트맵 색인 파일: 서치 콘솔에서 sitemap.xml이 '가져올 수 없음'으로 멈출 때 새 주소로 제출하는 용도
    latest_mod = max([p.get("updated", p["date"]) for p in posts], default=date.today().isoformat())
    w("sitemap_index.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
      '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      f'<sitemap><loc>{SITE_URL}/sitemap.xml</loc><lastmod>{latest_mod}</lastmod></sitemap>\n'
      '</sitemapindex>\n')
    w("rss.xml", rss_xml(posts))
    w("robots.txt", robots_txt())
    w("search.json", search_json(posts))
    w("site.webmanifest", json.dumps({"name": SITE_NAME, "short_name": SITE_NAME, "start_url": "./", "display": "standalone",
                                      "background_color": "#ffffff", "theme_color": THEME,
                                      "icons": [{"src": "assets/brand/logo-512.png", "sizes": "512x512", "type": "image/png"},
                                                {"src": "assets/brand/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"}]},
                                     ensure_ascii=False))
    print(f"{out.name}/ 에 글 {len(posts)}개, 보이는 카테고리 {sorted(ACTIVE)}, sitemap·rss·robots 빌드")


if __name__ == "__main__":
    main()
