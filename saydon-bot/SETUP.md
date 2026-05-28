# 세이딸깍 일정 봇 설정 가이드

## 1. 텔레그램 봇 토큰 발급

1. 텔레그램에서 **@BotFather** 검색
2. `/newbot` → 봇 이름/username 입력
3. 받은 토큰을 `TELEGRAM_BOT_TOKEN`에 설정

## 2. Anthropic API 키

1. https://console.anthropic.com 에서 API 키 발급
2. `ANTHROPIC_API_KEY`에 설정

## 3. Google Calendar 서비스 계정 설정

1. [Google Cloud Console](https://console.cloud.google.com) → 프로젝트 생성
2. **Google Calendar API** 활성화
3. **서비스 계정** 생성 → JSON 키 다운로드 → `credentials.json`으로 저장
4. 내 Google Calendar → 설정 → 특정 사용자 공유 → 서비스 계정 이메일 추가 (수정 권한)
5. `GOOGLE_CALENDAR_ID=primary` (또는 특정 캘린더 ID)

## 4. Notion 통합 설정

1. https://www.notion.so/my-integrations 에서 통합 생성
2. 토큰을 `NOTION_API_KEY`에 설정
3. Notion에서 할일 데이터베이스 생성 (아래 속성 필요):
   - `Name` (title)
   - `Due Date` (date)
   - `Priority` (select: High/Medium/Low)
   - `Notes` (rich_text)
   - `Status` (status: Not Started/In Progress/Done)
4. 데이터베이스 페이지 우상단 ⋯ → 연결 → 만든 통합 추가
5. 데이터베이스 URL에서 ID 복사 → `NOTION_DATABASE_ID`에 설정

## 5. KakaoTalk 나에게 보내기 설정

1. https://developers.kakao.com 에서 앱 생성
2. 앱 설정 → 플랫폼 → Web → 도메인 추가 (`http://localhost:5000`)
3. 카카오 로그인 → 동의항목 → `talk_message` 활성화
4. REST API 키를 `KAKAO_REST_API_KEY`에 설정
5. 토큰 발급:
   ```bash
   python kakao_auth.py
   ```
6. 출력된 `KAKAO_ACCESS_TOKEN`, `KAKAO_REFRESH_TOKEN`을 `.env`에 저장

## 6. 실행

### 로컬 실행
```bash
cp .env.example .env
# .env 파일 편집 후

pip install -r requirements.txt
python -m bot.main
```

### Docker 실행
```bash
cp .env.example .env
# .env 파일 편집 후

docker-compose up -d
docker-compose logs -f
```

## 사용 방법

텔레그램에서 봇을 찾아 아래 파일/메시지를 전송:
- PDF 파일 (텍스트 or 스캔)
- 회의록/공문 사진
- 한글(HWP) 파일
- Word(DOCX) 파일
- 텍스트로 직접 입력
- 음성 메시지

봇이 자동으로:
1. 내용 분석 (Claude AI)
2. 일정 → Google Calendar 등록
3. 할일 → Notion 데이터베이스 추가
4. 요약 → 카카오톡 나에게 보내기
