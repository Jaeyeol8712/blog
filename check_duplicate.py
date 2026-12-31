#!/usr/bin/env python3
"""새로 요청받은 제품이 이미 올라간 글과 겹치는지 검사한다. (글을 쓰기 전에 실행)

사용법:  python3 check_duplicate.py "키워드" ["키워드2" ...]
예:      python3 check_duplicate.py "RM70F90M1ZD 삼성 냉장고" "멀티비타민 오쏘몰 이뮨 30일분"

결과
  ⛔ 같은 모델  — 모델 번호가 완전히 같은 글이 있음 → 쓰기 전에 사용자에게 알린다
  ⚠️ 비슷한 모델 — 모델 번호 앞부분이 같음(색상·용량·연식 차이일 수 있음) → 사용자에게 알린다
  ⚠️ 비슷한 이름 — 제품 이름 단어가 많이 겹침 → 사용자에게 알린다
  ✅ 겹침 없음
겹침이 하나라도 있으면 종료 코드 1.
"""
import json
import re
import sys
from pathlib import Path

POSTS = Path(__file__).parent / "posts"

# 이름 비교에서 뺄 흔한 말
STOP = {"추천", "세트", "제품", "가격", "정리", "비교", "후기", "신형", "정품", "공식", "최신",
        "세탁기", "건조기", "냉장고", "청소기", "무선", "에어컨", "tv", "티비", "가전", "여행", "패키지",
        "삼성", "lg", "엘지", "삼성전자", "lg전자", "비스포크", "오브제컬렉션", "ai"}


def models(text):
    """영문+숫자가 섞인 5자 이상 토큰 = 모델 번호로 본다 (예: RM70F90M1GD, MDM-3577, FX23WNR-2WQ)."""
    out = set()
    for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]{3,}[A-Za-z0-9]", text):
        if re.search(r"\d", t) and re.search(r"[A-Za-z]", t):
            out.add(t.upper())
    return out


def name_words(text):
    words = set()
    for w in re.findall(r"[가-힣A-Za-z]{2,}", text.lower()):
        if w not in STOP and not re.search(r"\d", w):
            words.add(w)
    return words


def similar_model(a, b):
    a2, b2 = a.replace("-", ""), b.replace("-", "")
    if a2 == b2:
        return False
    n = min(len(a2), len(b2))
    if n < 6:
        return False
    common = 0
    while common < n and a2[common] == b2[common]:
        common += 1
    # 끝 2~3자(색상·연식 코드)만 다르면 비슷한 모델 (예: WD80H25THW ≈ WD80H25BHY)
    if common >= max(6, n - 3):
        return True
    # 같은 시리즈 다른 용량 (예: WD90H25BHW ≈ WD80H25BHY): 같은 글자 수, 앞 2자 같고 75% 이상 같은 글자
    from difflib import SequenceMatcher
    return len(a2) == len(b2) and a2[:2] == b2[:2] and SequenceMatcher(None, a2, b2).ratio() >= 0.75


AROUND_URL = "https://raw.githubusercontent.com/Jaeyeol8712/Transtool/main/scripts/connect_posts.py"


def around_posts():
    """자매 사이트 어라운드툴 추천 모음 글 (keyword·product·title). 못 받으면 빈 목록."""
    import re, urllib.request
    try:
        s = urllib.request.urlopen(AROUND_URL, timeout=15).read().decode("utf-8")
    except Exception as ex:
        print(f"(어라운드툴 글 목록을 못 받아 건너뜀: {ex})")
        return []
    out = []
    for part in re.split(r'''["']slug["']\s*:\s*''', s)[1:]:
        g = lambda k: (re.search(r'''["']%s["']\s*:\s*["']([^"']+)''' % k, part) or [None, ""])[1]
        slug = part.split(",")[0].strip().strip("\"'")
        out.append({"slug": slug, "keyword": g("keyword"), "product": g("product"), "title": g("title"),
                    "date": g("date"), "_site": "aroundtool"})
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    posts = []
    for f in sorted(POSTS.glob("*.json")):
        if f.name.startswith("_"):
            continue
        p = json.loads(f.read_text(encoding="utf-8"))
        text = " ".join([p.get("keyword", ""), p.get("product", ""), p.get("title", ""), p.get("slug", "")])
        posts.append((p, models(text), name_words(" ".join([p.get("keyword", ""), p.get("product", "")]))))
    for p in around_posts():
        text = " ".join([p["keyword"], p["product"], p["title"], p["slug"]])
        posts.append((p, models(text), name_words(" ".join([p["keyword"], p["product"]]))))

    found = False
    for kw in sys.argv[1:]:
        km, kn = models(kw), name_words(kw)
        hits = []
        for p, pm, pn in posts:
            same = km & pm
            near = {f"{a}≈{b}" for a in km for b in pm if similar_model(a, b)}
            name_overlap = len(kn & pn) / len(kn) if kn else 0
            if same:
                hits.append(("⛔ 같은 모델", ", ".join(sorted(same)), p))
            elif near:
                hits.append(("⚠️ 비슷한 모델", ", ".join(sorted(near)), p))
            elif not km and name_overlap >= 0.6:
                hits.append(("⚠️ 비슷한 이름", ", ".join(sorted(kn & pn)), p))
        print(f"\n[{kw}]")
        if not hits:
            print("  ✅ 겹침 없음")
        for kind, why, p in hits:
            found = True
            print(f"  {kind}: {why}")
            print(f"     → 기존 글: {p['title']}")
            if p.get("_site") == "aroundtool":
                print(f"       어라운드툴: https://aroundtool.com/shop-{p['slug']}.html  → 같은 키워드·각도 금지, 모델 번호·다른 쓰임새로")
            else:
                print(f"       주소: posts/{p['slug']}.html  (올린 날 {p['date']})")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
