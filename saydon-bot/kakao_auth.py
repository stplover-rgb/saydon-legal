"""
KakaoTalk OAuth2 초기 토큰 발급 스크립트 (1회 실행).

사용법:
  1. .env에 KAKAO_REST_API_KEY, KAKAO_REDIRECT_URI 설정
  2. python kakao_auth.py
  3. 출력된 URL에서 인증 완료 후 받은 code를 입력
  4. 출력된 access_token, refresh_token을 .env에 저장
"""
import os
import sys
import webbrowser
import httpx
from dotenv import load_dotenv

load_dotenv()

REST_API_KEY = os.getenv("KAKAO_REST_API_KEY")
REDIRECT_URI = os.getenv("KAKAO_REDIRECT_URI", "http://localhost:5000/oauth")

AUTH_URL = (
    f"https://kauth.kakao.com/oauth/authorize"
    f"?client_id={REST_API_KEY}"
    f"&redirect_uri={REDIRECT_URI}"
    f"&response_type=code"
    f"&scope=talk_message"
)

TOKEN_URL = "https://kauth.kakao.com/oauth/token"


def main():
    if not REST_API_KEY:
        print("❌ KAKAO_REST_API_KEY 환경변수를 .env에 설정하세요.")
        sys.exit(1)

    print("=" * 60)
    print("KakaoTalk OAuth2 초기 인증")
    print("=" * 60)
    print(f"\n아래 URL을 브라우저에서 열고 카카오 계정으로 로그인하세요:\n")
    print(AUTH_URL)
    print()

    try:
        webbrowser.open(AUTH_URL)
    except Exception:
        pass

    code = input("인증 완료 후 redirect URL에서 code= 값을 입력하세요: ").strip()

    resp = httpx.post(
        TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "client_id": REST_API_KEY,
            "redirect_uri": REDIRECT_URI,
            "code": code,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    if resp.status_code != 200:
        print(f"❌ 토큰 발급 실패: {resp.text}")
        sys.exit(1)

    data = resp.json()
    print("\n✅ 토큰 발급 성공! .env 파일에 아래 값을 추가하세요:\n")
    print(f"KAKAO_ACCESS_TOKEN={data['access_token']}")
    print(f"KAKAO_REFRESH_TOKEN={data.get('refresh_token', '')}")


if __name__ == "__main__":
    main()
