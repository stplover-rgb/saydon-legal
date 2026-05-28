"""
Notion API 통합 - 할일(Tasks) 데이터베이스에 항목 추가.

Notion 데이터베이스 필요 속성:
  - Name (title): 할일 제목
  - Due Date (date): 마감일
  - Priority (select): high / medium / low
  - Notes (rich_text): 메모
  - Status (status): Not Started / In Progress / Done
"""
import os
from typing import Optional


def _get_client():
    from notion_client import AsyncClient
    api_key = os.getenv("NOTION_API_KEY")
    if not api_key:
        raise ValueError("NOTION_API_KEY 환경변수 미설정")
    return AsyncClient(auth=api_key)


def _task_to_page(task: dict, database_id: str) -> dict:
    props: dict = {
        "Name": {
            "title": [{"text": {"content": task.get("title", "할일")}}]
        }
    }

    if task.get("due_date"):
        props["Due Date"] = {"date": {"start": task["due_date"]}}

    priority = task.get("priority", "medium")
    priority_map = {"high": "High", "medium": "Medium", "low": "Low"}
    props["Priority"] = {"select": {"name": priority_map.get(priority, "Medium")}}

    if task.get("notes"):
        props["Notes"] = {
            "rich_text": [{"text": {"content": task["notes"][:2000]}}]
        }

    props["Status"] = {"status": {"name": "Not Started"}}

    return {
        "parent": {"database_id": database_id},
        "properties": props
    }


async def save_tasks(tasks: list[dict]) -> int:
    """할일 목록을 Notion 데이터베이스에 저장. 저장된 항목 수 반환."""
    if not tasks:
        return 0

    database_id = os.getenv("NOTION_DATABASE_ID")
    if not database_id:
        raise ValueError("NOTION_DATABASE_ID 환경변수 미설정")

    client = _get_client()
    count = 0
    for task in tasks:
        page = _task_to_page(task, database_id)
        await client.pages.create(**page)
        count += 1
    return count
