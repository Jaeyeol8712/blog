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
    layouts = [(p["date"], p.get("time", ""), p.get("layout", "?"), s) for s, p in posts.items()]
    recent = [l for *_, l, _ in sorted(layouts)[-3:]]
    print(f"최근 글 구성 유형(오래된→최신): {recent}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
