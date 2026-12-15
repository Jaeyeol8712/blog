# blog

네이버 쇼핑 커넥트 추천 글 블로그.

- 글: `posts/<slug>.json` (형식은 `posts/_example.json` 참고, `_`로 시작하는 파일은 빌드에서 빠짐)
- 카테고리: 글이 1개 이상 있는 카테고리만 탭·홈·활동정보에 나타남. 글 JSON의 `category`에 `electronics`(전자제품) 또는 `living`(생활용품). 새 카테고리는 `build.py`의 `CATEGORIES`에 한 줄 추가
- 이미지: `assets/<slug>/`
- 화면: 홈(최근 게시물·카테고리별 최근 5개 + 전체보기), `category/<키>.html`(카테고리 전체), `all.html`(전체 글). 최근 글 수는 `build.py`의 `RECENT`
- 빌드: `python3 build.py` → `docs/`
- 미리보기(예시 글 포함): `python3 build.py --preview` → `preview/`
- 공개: GitHub 저장소 Settings → Pages → Branch `main`, 폴더 `/docs`

본문 블록: 문단 문자열(`<b>` 허용), `"{photo}"` 제품 사진, `"{cta}"` 회색 바 + 빨간 링크 + 상품 카드,
`{"type":"features", ...}` 번호 기능 타일, `{"type":"img", ...}` 이미지, `{"type":"h3", ...}` 소제목.

## SEO
- `build.py` 맨 위 설정: `SITE_URL`(개인 도메인 연결 시 변경), `VERIFY_META`(구글·네이버·빙 인증 태그 값), `DAUM_ROBOTS_LINE`(다음 robots.txt 인증 문자열)
- 자동 생성: canonical, Open Graph·트위터 카드(공유 이미지 1200×630 `og.jpg`), 구조화 데이터(BlogPosting·BreadcrumbList·WebSite·CollectionPage·ItemList), `sitemap.xml`(이미지 포함), `rss.xml`, `robots.txt`, `404.html`
- 글을 고치면 JSON에 `"updated": "YYYY-MM-DD"` → dateModified·사이트맵 lastmod 갱신
- 제출할 주소: 사이트맵 `SITE_URL/sitemap.xml`, RSS `SITE_URL/rss.xml`
