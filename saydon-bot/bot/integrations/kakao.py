"""
KakaoTalk 나에게 보내기 REST API 통합.
초기 OAuth2 토큰은 kakao_auth.py 스크립트로 발급 후 .env에 설정.
"""
import os
import json
import httpx
from typing import Optional


KAKAO_MEMO_URL = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
KAKAO_TOKEN_URL = "https://kauth.kakao.com/oauth/token"


async def _refresh_access_token() -> Optional[str]:
    """Refresh Token으로 Access Token 갱신."""
    refresh_token = os.getenv("KAKAO_REFRESH_TOKEN")
    rest_api_key = os.getenv("KAKAO_REST_API_KEY")
    if not refresh_token or not rest_api_key:
        return None

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            KAKAO_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": rest_api_key,
                "refresh_token": refresh_token,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if resp.status_code == 200:
            data = resp.json()
            new_token = data.get("access_token")
            if new_token:
                os.environ["KAKAO_ACCESS_TOKEN"] = new_token
            if data.get("refresh_token"):
                os.environ["KAKAO_REFRESH_TOKEN"] = data["refresh_token"]
            return new_token
    return None


async def send_memo(text: str) -> bool:
    """카카오톡 나에게 보내기. 성공 시 True 반환."""
    access_token = os.getenv("KAKAO_ACCESS_TOKEN")
    if not access_token:
        return False

    # 200자 제한 - 긴 메시지는 여러 번 분할 전송
    MAX_LEN = 200
    chunks = [text[i:i+MAX_LEN] for i in range(0, len(text), MAX_LEN)]

    async with httpx.AsyncClient() as client:
        for chunk in chunks:
            template = {
                "object_type": "text",
                "text": chunk,
                "link": {
                    "web_url": "https://www.kakaocorp.com",
                    "mobile_web_url": "https://www.kakaocorp.com"
                }
            }
            resp = await client.post(
                KAKAO_MEMO_URL,
                data={"template_object": json.dumps(template, ensure_ascii=False)},
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/x-www-form-urlencoded",
                }
            )
            if resp.status_code == 401:
                # 토큰 만료 → 갱신 후 재시도
                new_token = await _refresh_access_token()
                if not new_token:
                    return False
                resp = await client.post(
                    KAKAO_MEMO_URL,
                    data={"template_object": json.dumps(template, ensure_ascii=False)},
                    headers={
                        "Authorization": f"Bearer {new_token}",
                        "Content-Type": "application/x-www-form-urlencoded",
                    }
                )
            if resp.status_code != 200:
                return False
    return True


async def send_schedule_summary(result: dict) -> bool:
    """일정/할일 요약을 카카오톡으로 전송."""
    events = result.get("events", [])
    tasks = result.get("tasks", [])
    summary = result.get("summary", "")

    lines = ["[세이딸깍 일정 알림]"]
    if summary:
        lines.append(f"📋 {summary}")

    if events:
        lines.append(f"\n📅 일정 {len(events)}건")
        for e in events[:3]:  # 카카오 200자 제한으로 최대 3개
            date_str = e.get("date", "날짜 미상")
            time_str = e.get("time", "")
            lines.append(f"• {e['title']} ({date_str} {time_str})")

    if tasks:
        lines.append(f"\n✅ 할일 {len(tasks)}건")
        for t in tasks[:3]:
            lines.append(f"• {t['title']}")

    text = "\n".join(lines)
    return await send_memo(text)
