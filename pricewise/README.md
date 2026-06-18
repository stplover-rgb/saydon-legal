# 적당가 (PriceWise) — 가격 조언 웹앱 MVP

쇼핑몰·중고장터에서 본 가격이 **싼지/적당한지/비싼지**를 시세 기준으로 알려주는 모바일 웹앱입니다.

> 합리적 구매 의사결정을 돕는 것이 목표입니다. 시세는 공개 쇼핑 검색 데이터 표본 기준이며 참고용입니다.

## 동작 방식

1. 사용자가 **상품명 + 보고 있는 가격 + 상태(새/중고)** 입력
2. 서버가 **네이버 쇼핑 검색 API**로 동일/유사 상품의 시세 표본을 수집
3. 가격 분포(최저·중앙·최고, 25~75 분위)를 계산
4. 입력 가격이 분포의 어디에 위치하는지로 **적정/저렴/비쌈** 판정 + 근거 제시
   - 중고는 신품 시세를 감가(기본 55~80%)해 기대 시세 구간을 추정

데이터 출처는 **합법적인 공식 API + 사용자 입력** 조합입니다. 중고 플랫폼 크롤링은 약관·법적 리스크가 있어 사용하지 않습니다.

## 실행

```bash
cd pricewise
node server.js
# → http://localhost:3000
```

- **외부 의존성 없음**(Node 내장 모듈만 사용). `npm install` 불필요.
- API 키가 없으면 **데모 모드**(목 데이터)로 바로 체험 가능.
- 실시세를 쓰려면 환경변수를 설정하세요:

```bash
export NAVER_CLIENT_ID=발급받은_ID
export NAVER_CLIENT_SECRET=발급받은_SECRET
node server.js
```

키는 https://developers.naver.com 에서 "검색 > 쇼핑" API로 발급받습니다. (`.env.example` 참고)

## 테스트

```bash
cd pricewise
node --test
```

## 구조

```
pricewise/
├── server.js          # 정적 파일 + /api/advise 엔드포인트 (내장 http)
├── src/
│   ├── judge.js       # 가격 판정 핵심 로직 (순수 함수)
│   └── naver.js       # 네이버 쇼핑 API 클라이언트 (키 없으면 목 데이터)
├── public/            # 모바일 웹 프론트엔드
│   ├── index.html
│   ├── styles.css
│   └── app.js
└── test/judge.test.js # 판정 로직 단위 테스트
```

## API

`POST /api/advise`

```json
{ "query": "에어팟 프로 2세대", "price": 89000, "condition": "new" }
```

응답에는 `verdict`(판정), `level`, `fairRange`(적정 구간), `stats`(시세 통계), `reason`(근거), `samples`(참고 시세)가 포함됩니다.

## 다음 단계 아이디어

- 카테고리별 감가율 세분화(전자기기/의류/가전 등)
- 사진/링크로 상품 자동 인식(OCR·상품 매칭)
- 가격 알림(원하는 가격 도달 시 알림)
- 사용자 크라우드소싱 중고 실거래가 누적
