# blog

네이버 쇼핑 커넥트 추천 글 블로그.

- 글: `posts/<slug>.json` (형식은 `posts/_example.json` 참고, `_`로 시작하는 파일은 빌드에서 빠짐)
- 이미지: `assets/<slug>/`
- 빌드: `python3 build.py` → `docs/`
- 미리보기(예시 글 포함): `python3 build.py --preview` → `preview/`
- 공개: GitHub 저장소 Settings → Pages → Branch `main`, 폴더 `/docs`

본문 블록: 문단 문자열(`<b>` 허용), `"{photo}"` 제품 사진, `"{cta}"` 회색 바 + 빨간 링크 + 상품 카드,
`{"type":"features", ...}` 번호 기능 타일, `{"type":"img", ...}` 이미지, `{"type":"h3", ...}` 소제목.
