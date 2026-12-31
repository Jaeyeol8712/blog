#!/usr/bin/env python3
"""글끼리 문장·표현이 겹치는지 검사한다 (유사문서 방지).

사용법:  python3 check_similar.py              -> 모든 글 쌍 검사
         python3 check_similar.py <slug>       -> 이 글을 나머지 글과 비교

기준: 5어절 겹침(자카드) 0.05 이상이거나, 15자 이상 같은 문장이 있으면 경고.
키워드(각 글의 keyword)와 대가성 문구 등 고정 문구는 빼고 비교한다.
"""
import json
import re
import sys
from itertools import combinations
from pathlib import Path

POSTS = Path(__file__).parent / "posts"
LIMIT = 0.05


def text_of(p):
    parts = [p.get("headline", ""), p.get("desc", "")]

    def walk(x):
        if isinstance(x, str):
            if not x.startswith("{"):
                parts.append(x)
        elif isinstance(x, dict):
            for k, v in x.items():
                if k not in ("type", "emoji", "image", "color"):
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(p["body"])
    t = re.sub(r"<[^>]+>", " ", " ".join(parts))
    for k in [p.get("keyword", ""), p.get("product", "")]:
        if k:
            t = t.replace(k, " ")
    return re.sub(r"\s+", " ", t).strip()


def shingles(t, n=5):
    w = t.split()
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def sentences(t):
    return {s.strip() for s in re.split(r"(?<=[.?!요다])\s+", t) if len(s.strip()) >= 15}


def compare(a, b):
    ta, tb = text_of(a), text_of(b)
    A, B = shingles(ta), shingles(tb)
    j = len(A & B) / len(A | B) if A | B else 0
    same = sentences(ta) & sentences(tb)
    return j, same


STRUCT_FROM = "2027-01-01"   # 이 날짜 이후 새 글부터 틀(블록 순서) 검사
STRUCT_LIMIT = 0.80          # 직전 5개 글과 전체 뼈대(문단·소제목 포함) 유사도 상한
BLOCK_LIMIT = 0.70           # 직전 5개 글과 특수 블록(사진·구매상자·표·이유·질문 등) 순서 유사도 상한


def skeleton(p):
    """글의 뼈대: 블록 종류 순서 (문단 연속은 하나로)."""
    out = []
    for b in p["body"]:
        x = b if isinstance(b, str) and b.startswith("{") else ("p" if isinstance(b, str) else b.get("type"))
        if not (out and out[-1] == x == "p"):
            out.append(x)
    return out


def blocks_only(p):
    """문단·소제목을 뺀 특수 블록 순서 — 화면에서 눈에 띄는 틀."""
    return [x for x in skeleton(p) if x not in ("p", "h3")]


def titles(p):
    """블록 제목 틀 (키워드·제품명·숫자를 지운 why·checklist·features 제목)."""
    out = set()
    for b in p["body"]:
        if isinstance(b, dict):
            for k in ("title", "kicker", "big", "caption"):
                t = b.get(k)
                if t:
                    for w in [p.get("keyword", ""), p.get("product", ""), p.get("model", "")]:
                        if w:
                            t = t.replace(w, "")
                    t = re.sub(r"[0-9A-Za-z\-+]+", "#", t).strip()
                    if len(t) >= 6:
                        out.add(t)
    return out


def structure_check(posts, target):
    from difflib import SequenceMatcher
    p = posts[target]
    if p["date"] < STRUCT_FROM:
        return 0
    order = sorted((q["date"], q.get("time", ""), s) for s, q in posts.items() if s != target
                   and (q["date"], q.get("time", "")) <= (p["date"], p.get("time", "")))
    recent = [s for *_, s in order[-5:]]
    me, bad = skeleton(p), 0
    for s in recent:
        r = SequenceMatcher(None, me, skeleton(posts[s])).ratio()
        r2 = SequenceMatcher(None, blocks_only(p), blocks_only(posts[s])).ratio()
        if r >= STRUCT_LIMIT or r2 >= BLOCK_LIMIT:
            bad += 1
            print(f"⚠️  틀 겹침 {target} ↔ {s}: 전체 뼈대 {r:.2f}(기준 {STRUCT_LIMIT} 미만) · 특수 블록 순서 {r2:.2f}(기준 {BLOCK_LIMIT} 미만)")
    if recent:
        prev = skeleton(posts[recent[-1]])
        if me[:4] == prev[:4]:
            bad += 1
            print(f"⚠️  시작 4블록이 직전 글({recent[-1]})과 같아요: {' '.join(me[:4])}")
        lk = lambda q: (q.get("look", {}).get("answer", "box"), q.get("look", {}).get("toc", "list"))
        if lk(p) == lk(posts[recent[-1]]):
            bad += 1
            print(f"⚠️  화면 모양(look: 한 줄 답·목차)이 직전 글({recent[-1]})과 같아요: {lk(p)} → answer(box/card/line)·toc(list/chips/none)를 바꾸세요")
        dup = titles(p) & set().union(*(titles(posts[s]) for s in recent[-3:]))
        for t in sorted(dup):
            bad += 1
            print(f"⚠️  블록 제목 틀이 최근 글과 같아요: '{t}'")
    print(f"뼈대 {target}: {' '.join(blocks_only(p))}")
    return bad


def main():
    posts = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(POSTS.glob("*.json"))
             if not f.name.startswith("_")}
    target = sys.argv[1] if len(sys.argv) > 1 else None
    pairs = ([(target, s) for s in posts if s != target] if target else list(combinations(posts, 2)))
    bad = 0
    for x, y in pairs:
        j, same = compare(posts[x], posts[y])
        flag = j >= LIMIT or same
        bad += bool(flag)
        print(f"{'⚠️ ' if flag else 'OK '} {x} ↔ {y}: 5어절 겹침 {j:.3f}" + (f", 같은 문장 {len(same)}개" if same else ""))
        for s in sorted(same):
            print(f"     - {s}")
    if target:
        bad += structure_check(posts, target)
    else:
        for t in posts:
            bad += structure_check(posts, t)
    layouts = [(p["date"], p.get("time", ""), p.get("layout", "?"), s) for s, p in posts.items()]
    recent = [l for *_, l, _ in sorted(layouts)[-3:]]
    print(f"최근 글 구성 유형(오래된→최신): {recent}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
