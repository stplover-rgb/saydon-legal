"""
Google Calendar API 통합.
서비스 계정(Service Account) 사용 - OAuth 팝업 없이 서버에서 직접 동작.
"""
import os
import json
from datetime import datetime, date
from typing import Optional


def _get_service():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds_path = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials.json")
    scopes = ["https://www.googleapis.com/auth/calendar"]

    if not os.path.exists(creds_path):
        raise FileNotFoundError(f"Google 서비스 계정 키 파일 없음: {creds_path}")

    credentials = service_account.Credentials.from_service_account_file(
        creds_path, scopes=scopes
    )
    return build("calendar", "v3", credentials=credentials)


def _make_event_body(event: dict, calendar_id: str) -> dict:
    title = event.get("title", "제목 없음")
    event_date = event.get("date")
    start_time = event.get("time")
    end_time = event.get("end_time")
    location = event.get("location")
    description = event.get("description")

    body = {
        "summary": title,
        "location": location,
        "description": description,
    }

    if event_date and start_time:
        start_dt = f"{event_date}T{start_time}:00"
        if end_time:
            end_dt = f"{event_date}T{end_time}:00"
        else:
            # 기본 1시간
            hour = int(start_time.split(":")[0])
            minute = start_time.split(":")[1]
            end_dt = f"{event_date}T{(hour+1):02d}:{minute}:00"
        body["start"] = {"dateTime": start_dt, "timeZone": "Asia/Seoul"}
        body["end"] = {"dateTime": end_dt, "timeZone": "Asia/Seoul"}
    elif event_date:
        body["start"] = {"date": event_date}
        body["end"] = {"date": event_date}
    else:
        today = date.today().isoformat()
        body["start"] = {"date": today}
        body["end"] = {"date": today}

    return body


async def save_events(events: list[dict]) -> list[str]:
    """일정 목록을 Google Calendar에 저장. 생성된 이벤트 URL 목록 반환."""
    if not events:
        return []

    calendar_id = os.getenv("GOOGLE_CALENDAR_ID", "primary")
    try:
        service = _get_service()
        urls = []
        for event in events:
            body = _make_event_body(event, calendar_id)
            created = service.events().insert(
                calendarId=calendar_id, body=body
            ).execute()
            urls.append(created.get("htmlLink", ""))
        return urls
    except Exception as e:
        raise RuntimeError(f"Google Calendar 저장 실패: {e}") from e
