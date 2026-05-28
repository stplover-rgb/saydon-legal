"""
Claude API를 사용해 텍스트/이미지에서 일정과 할일을 추출.
"""
import json
import os
from datetime import date
from typing import Optional

import anthropic

_client = None


def _get_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    return _client


SYSTEM_PROMPT = """당신은 한국어 문서에서 일정(events)과 할일(tasks)을 정확하게 추출하는 AI입니다.

## 추출 규칙
1. **일정(events)**: 특정 날짜/시간에 발생하는 약속, 회의, 행사, 마감일이 있는 이벤트
2. **할일(tasks)**: 수행해야 할 작업, 구체적 날짜 없어도 됨

## 날짜 처리
- 오늘 날짜: {today}
- "다음 주", "이번 달 말" 등 상대적 표현 → 절대 날짜(YYYY-MM-DD)로 변환
- 연도 미언급 → 문맥상 가장 합리적인 연도 추론 (보통 {year})
- 날짜를 특정할 수 없으면 null

## 출력 형식 (반드시 유효한 JSON만 출력)
{{
  "events": [
    {{
      "title": "일정 제목",
      "date": "YYYY-MM-DD",
      "time": "HH:MM",
      "end_time": "HH:MM",
      "location": "장소 (없으면 null)",
      "description": "상세 내용 (없으면 null)"
    }}
  ],
  "tasks": [
    {{
      "title": "할일 제목",
      "due_date": "YYYY-MM-DD (없으면 null)",
      "priority": "high|medium|low",
      "notes": "관련 메모 (없으면 null)"
    }}
  ],
  "summary": "문서 핵심 요약 (1-2문장)"
}}

일정도 할일도 없으면 빈 배열로 반환하세요. JSON 외 다른 텍스트는 절대 출력하지 마세요."""


async def extract_schedules_from_text(text: str) -> dict:
    """텍스트에서 일정/할일 추출."""
    today = date.today().isoformat()
    year = date.today().year

    client = _get_client()
    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=SYSTEM_PROMPT.format(today=today, year=year),
        messages=[
            {"role": "user", "content": f"다음 문서에서 일정과 할일을 추출해주세요:\n\n{text}"}
        ]
    )
    return _parse_response(response.content[0].text)


async def extract_schedules_from_images(images: list[tuple[str, str]]) -> dict:
    """이미지 목록(base64, mime_type)에서 일정/할일 추출. Claude Vision 사용."""
    today = date.today().isoformat()
    year = date.today().year

    content = []
    for b64_data, mime_type in images:
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": mime_type,
                "data": b64_data
            }
        })
    content.append({
        "type": "text",
        "text": "위 이미지(들)에서 일정과 할일을 모두 추출해주세요."
    })

    client = _get_client()
    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=SYSTEM_PROMPT.format(today=today, year=year),
        messages=[{"role": "user", "content": content}]
    )
    return _parse_response(response.content[0].text)


async def extract_schedules_from_mixed(text: str, images: list[tuple[str, str]]) -> dict:
    """텍스트 + 이미지 혼합에서 추출 (스캔 PDF 등)."""
    today = date.today().isoformat()
    year = date.today().year

    content = []
    for b64_data, mime_type in images:
        content.append({
            "type": "image",
            "source": {"type": "base64", "media_type": mime_type, "data": b64_data}
        })
    prompt = "위 이미지(들)에서 일정과 할일을 추출해주세요."
    if text:
        prompt = f"다음 텍스트와 이미지에서 일정과 할일을 추출해주세요:\n\n{text}"
    content.append({"type": "text", "text": prompt})

    client = _get_client()
    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=SYSTEM_PROMPT.format(today=today, year=year),
        messages=[{"role": "user", "content": content}]
    )
    return _parse_response(response.content[0].text)


def _parse_response(raw: str) -> dict:
    """Claude 응답 텍스트에서 JSON 파싱."""
    raw = raw.strip()
    # ```json ... ``` 블록 제거
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
    try:
        result = json.loads(raw)
        result.setdefault("events", [])
        result.setdefault("tasks", [])
        result.setdefault("summary", "")
        return result
    except json.JSONDecodeError:
        return {"events": [], "tasks": [], "summary": "파싱 실패", "raw": raw}


def format_result_message(result: dict) -> str:
    """추출 결과를 텔레그램/카카오 메시지 형식으로 변환."""
    lines = []
    events = result.get("events", [])
    tasks = result.get("tasks", [])
    summary = result.get("summary", "")

    if summary:
        lines.append(f"📋 *문서 요약*\n{summary}\n")

    if events:
        lines.append(f"📅 *추출된 일정 ({len(events)}건)*")
        lines.append("━" * 20)
        for e in events:
            lines.append(f"📌 *{e['title']}*")
            date_str = e.get("date") or "날짜 미상"
            time_str = e.get("time") or ""
            end_time = e.get("end_time") or ""
            if time_str:
                time_range = f"{time_str}~{end_time}" if end_time else time_str
                lines.append(f"   🗓 {date_str} {time_range}")
            else:
                lines.append(f"   🗓 {date_str}")
            if e.get("location"):
                lines.append(f"   📍 {e['location']}")
            if e.get("description"):
                lines.append(f"   📝 {e['description']}")
            lines.append("")
    else:
        lines.append("📅 *추출된 일정*: 없음\n")

    if tasks:
        lines.append(f"✅ *할일 목록 ({len(tasks)}건)*")
        lines.append("━" * 20)
        priority_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}
        for t in tasks:
            p = priority_emoji.get(t.get("priority", "medium"), "🟡")
            due = f" (마감: {t['due_date']})" if t.get("due_date") else ""
            lines.append(f"{p} {t['title']}{due}")
            if t.get("notes"):
                lines.append(f"   └ {t['notes']}")
    else:
        lines.append("✅ *할일 목록*: 없음")

    return "\n".join(lines)
