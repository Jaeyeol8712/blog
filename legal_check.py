#!/usr/bin/env python3
"""발행 전 법률 점검 (대표 지시 2027-01-01). 글·캡션·HTML·픽 감별사 글 JSON을 읽어 걸리는 말을 찾는다.

  python3 legal_check.py 파일 [파일…]      ⛔가 하나라도 있으면 끝 코드 1
⛔ 고치기 전에는 올리지 않는다 / ⚠️ 사람이 읽고 판단한다.
말만 찾는 도구다. 사진 권리, 사실 근거, 문맥은 사람이 따로 본다. 통과가 '법률 문제 없음'을 뜻하지 않는다.
"""
import html, json, re, sys
from pathlib import Path

NEG = re.compile(r"아니|않|없|금지|마세요|말고|상담|상의|주의|중인|중이|목적|이력")
RULES = [  # (등급, 이름, 정규식, 고치는 법, 부정문이면 ⚠️로 낮춤)
 ("⛔", "써 본 것처럼 보이는 말", r"내돈내산|직접 (?:써|사용해|먹어|입어) ?보니|(?<![가-힣])써 ?보니|사용해 ?보니|솔직 ?후기|실사용 후기", "공식 사양·판매처 표기 기준 설명으로 바꾼다", True),
 ("⛔", "근거 없는 최상급", r"최저가|(?:업계|국내|세계|판매|만족도|점유율) ?(?:최고|1위|NO\.? ?1)|역대급", "지우거나, 조사 기관·기간·범위가 있는 객관 자료와 함께 쓴다", True),
 ("⛔", "가짜 긴급성", r"품절 ?임박|마감 ?임박|오늘만|서두르세요|마지막 기회", "지운다. 실제 행사면 기간과 조건을 쓴다", True),
 ("⛔", "조건부 대가성 문구", r"수수료를? ?(?:제공 ?|지급 ?)?받을 수 ?(?:도 )?(?:있|있음)", "'수수료를 제공받습니다'처럼 확정해서 쓴다", False),
 ("⛔", "질병 치료·효능 단정", r"완치|부작용(?:이|은)? ?(?:전혀 )?없|(?:통증|디스크|관절염|불면증|당뇨|고혈압|거북목|탈모|아토피)[가-힣]{0,2} ?(?:치료|완화|개선|교정|예방)|혈액 ?순환(?:을|이)? ?(?:개선|촉진)|면역력(?:을|이)? ?(?:강화|증진|높)|세포 ?재생|독소 ?배출|해독", "허가·인정·표시된 문구만 그대로 쓰고 나머지는 지운다", True),
 ("⚠️", "절대적 표현", r"100 ?%|무조건|완벽(?:한|하게)|세계 ?최초|국내 ?최초|유일(?:한|하게)", "공식 근거가 있으면 출처·조건을 붙이고 없으면 지운다", False),
 ("⚠️", "시험 수치", r"\d+(?:\.\d+)? ?% ?(?:이상 )?(?:살균|제거|절감|감소|개선|차단)", "시험 기관·조건을 확인해 함께 쓰거나 뺀다", False),
 ("⚠️", "다른 회사 깎아내림", r"(?:타사|경쟁사|다른 브랜드)(?:보다|는|와 달리)", "같은 조건의 공식 수치 비교로 바꾼다", False),
 ("⚠️", "AI 표현", r"(?:AI|인공지능)(?:가|로) (?:만든|생성)|가상 ?인물", "가상인물이면 제목이나 첫 부분과 인물 옆에 '가상인물'을 표시한다", False),
]
DISC = re.compile(r"수수료(?:를|을)? ?(?:제공|지급) ?받(?:습니다|아요|음)|유료 ?광고|광고비(?:를)? ?지급|\[광고\]")
AFF = re.compile(r"naver\.me/|brandconnect\.naver|link\.coupang\.com|coupa\.ng|linkprice|ali\.ski|s\.click\.aliexpress")
IMG = re.compile(r"<img[^>]+src=['\"](https?://[^'\"]*(?:pstatic\.net|coupangcdn\.com|naver\.net)[^'\"]*)", re.I)


def strings(x):
    if isinstance(x, str): yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k not in ("link", "image", "src", "slug", "sources"): yield from strings(v)
    elif isinstance(x, list):
        for v in x: yield from strings(v)


def check(path):
    raw = Path(path).read_text(encoding="utf-8"); out = []; post = None
    if str(path).endswith(".json"):
        post = json.loads(raw)
        text = "\n".join(strings(post))
    else:
        text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
        text = re.sub(r"(?i)</?(?:p|div|li|h\d|tr|td|br|section|a|span)[^>]*>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    for lv, name, pat, fix, neg in RULES:
        for m in re.finditer(pat, text):
            s = max(text.rfind("\n", 0, m.start()), text.rfind(". ", 0, m.start())) + 1
            e = min([i for i in (text.find("\n", m.end()), text.find(". ", m.end())) if i >= 0] or [len(text)])
            sent = text[s:e].strip()
            rest = sent.replace(m.group(), "", 1)
            out.append(("⚠️" if neg and NEG.search(rest) else lv, name, sent[:110], fix))
    if post is not None:
        if post.get("link") and not post.get("image_rights"):
            out.append(("⚠️", "사진 권리 기록 없음", post.get("image", ""), "쓸 수 있는 근거(직접 촬영·판매처 허락·제휴 제공·무료 사진)를 image_rights에 적는다"))
        if post.get("category") == "health":
            out.append(("⚠️", "건강 제품", post.get("title", ""), "의료기기 허가·건강기능식품 표시와 광고 심의 대상인지 확인한다"))
    else:
        if AFF.search(raw):
            body = re.sub(r"\s+", " ", text).strip(); m = DISC.search(body); a = AFF.search(raw)
            if not m: out.append(("⛔", "제휴 링크가 있는데 대가성 표시 없음", "", "제목이나 첫 부분에 '수수료를 제공받습니다'를 넣는다"))
            elif raw.find(m.group()) > a.start(): out.append(("⚠️", "대가성 표시가 첫 제휴 링크보다 뒤", "", "제목이나 첫 부분으로 옮긴다"))
        for u in IMG.findall(raw): out.append(("⚠️", "판매처 이미지 주소를 그대로 씀", u[:100], "쓸 권리를 확인한다"))
    return sorted(dict.fromkeys(out), key=lambda r: r[0] != "⛔")


def main(files):
    bad = 0
    for f in files:
        r = check(f); stop = sum(x[0] == "⛔" for x in r); bad += stop
        print(f"■ {f}: ⛔ {stop} · ⚠️ {len(r) - stop}")
        for lv, name, sent, fix in r: print(f"  {lv} {name}: {sent}\n      → {fix}")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
