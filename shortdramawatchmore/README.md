# 숏드라마 더보기
독립 Cloudflare Worker + D1 + 정적 assets. 기존 Roleplay-Chat Pages 변경 없음.

## 최초 배포
Node.js 20+ 필요. 저장소의 shortdramawatchmore 폴더에서 실행:
1. npm install
2. npx wrangler login
3. npx wrangler d1 create shortdramawatchmore — 출력 database_id를 wrangler.toml의 REPLACE_WITH_D1_DATABASE_ID에 입력(이미 설정되어 있다면 생략).
4. npx wrangler d1 execute shortdramawatchmore --remote --file=schema.sql
5. npx wrangler deploy — roleplay-chat.com의 Cloudflare zone 권한이 있어야 custom domain이 연결됨.
6. npx wrangler secret put ADMIN_PASSWORD — 최소 8자 비밀번호(특수문자 사용 가능, 길고 고유한 비밀번호 권장). 저장소에 넣지 말 것. 설정 전 관리자 API 접근 불가.
7. https://shortdramawatchmore.roleplay-chat.com/manage 로그인 및 첫 작품 등록.

DNS에 해당 서브도메인이 이미 존재한다면 충돌을 확인하고 기존 서비스 삭제 없이 조정. Cloudflare 대시보드의 Worker Settings > Domains & Routes에서도 custom domain 설정 가능.

공개 페이지: 로고, 랜덤 목록, 공백/특수문자 무시, 한글·영문 오타 검색, 제목/줄거리 검색, 작품별 HTTPS 제휴 링크, 제휴 고지.
관리자: 비밀번호 서버 검증, 작품 등록/수정/삭제, 이미지 업로드(WebP 압축) 또는 HTTPS 이미지 URL. 비밀번호는 브라우저 메모리에서만 유지.
D1에는 압축 이미지 데이터 URL 저장. 포스터 원본은 공개 허가된 소재만 사용. 초기 데이터는 비어 있음.
테스트: npm test. 실배포 전 Cloudflare Access 또는 rate limiting으로 관리자 보호 추가 권장.
