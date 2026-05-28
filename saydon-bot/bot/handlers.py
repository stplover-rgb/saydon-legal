"""
텔레그램 봇 핸들러.
파일/사진/텍스트/음성 메시지를 받아 처리하고 결과를 저장.
"""
import os
import asyncio
import tempfile
from pathlib import Path

from telegram import Update, Message
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from . import file_processor as fp
from . import ai_processor as ai
from .integrations import google_calendar, notion_client, kakao


HELP_TEXT = """*세이딸깍 일정 봇* 🗓

무슨 형식이든 던져주세요! 자동으로 일정과 할일을 추출합니다.

*지원 형식:*
📄 PDF (텍스트/스캔 모두)
🖼 이미지 (JPG, PNG, WEBP)
📝 한글 파일 (HWP)
📃 Word 문서 (DOCX)
📋 텍스트 파일 (TXT, CSV)
🎤 음성 메시지
✍️ 그냥 텍스트로 입력

*저장 위치:*
📅 Google 캘린더 (일정)
✅ Notion (할일)
💬 카카오톡 나에게 보내기"""


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, parse_mode=ParseMode.MARKDOWN)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(HELP_TEXT, parse_mode=ParseMode.MARKDOWN)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """순수 텍스트 메시지 처리."""
    text = update.message.text.strip()
    if not text or text.startswith("/"):
        return
    await _process_and_reply(update, text_content=text)


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """문서 파일 처리 (PDF, HWP, DOCX, TXT 등)."""
    doc = update.message.document
    filename = doc.file_name or "unknown"
    file_type = fp.classify_file(filename, doc.mime_type or "")

    status_msg = await update.message.reply_text(f"⏳ *{filename}* 처리 중...", parse_mode=ParseMode.MARKDOWN)

    try:
        file_obj = await context.bot.get_file(doc.file_id)
        file_bytes = await file_obj.download_as_bytearray()
        file_bytes = bytes(file_bytes)
    except Exception as e:
        await status_msg.edit_text(f"❌ 파일 다운로드 실패: {e}")
        return

    await _process_file_bytes(update, status_msg, file_bytes, filename, file_type)


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """사진 메시지 처리."""
    photo = update.message.photo[-1]  # 가장 큰 해상도
    status_msg = await update.message.reply_text("⏳ 이미지 분석 중...", parse_mode=ParseMode.MARKDOWN)

    try:
        file_obj = await context.bot.get_file(photo.file_id)
        file_bytes = bytes(await file_obj.download_as_bytearray())
    except Exception as e:
        await status_msg.edit_text(f"❌ 이미지 다운로드 실패: {e}")
        return

    await _process_file_bytes(update, status_msg, file_bytes, "photo.jpg", "image")


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """음성 메시지 처리."""
    voice = update.message.voice
    status_msg = await update.message.reply_text("🎤 음성 변환 중...", parse_mode=ParseMode.MARKDOWN)

    try:
        file_obj = await context.bot.get_file(voice.file_id)
        file_bytes = bytes(await file_obj.download_as_bytearray())
    except Exception as e:
        await status_msg.edit_text(f"❌ 음성 다운로드 실패: {e}")
        return

    transcribed = await fp.extract_audio_text(file_bytes, "voice.ogg")
    if transcribed.startswith("[음성 변환 실패"):
        await status_msg.edit_text(f"❌ {transcribed}")
        return

    await status_msg.edit_text(f"🎤 변환된 텍스트:\n_{transcribed}_\n\n⏳ 일정 분석 중...", parse_mode=ParseMode.MARKDOWN)
    await _process_and_reply(update, text_content=transcribed, status_msg=status_msg)


async def handle_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """오디오 파일 처리."""
    audio = update.message.audio
    filename = audio.file_name or "audio.mp3"
    status_msg = await update.message.reply_text("🎵 오디오 변환 중...", parse_mode=ParseMode.MARKDOWN)

    try:
        file_obj = await context.bot.get_file(audio.file_id)
        file_bytes = bytes(await file_obj.download_as_bytearray())
    except Exception as e:
        await status_msg.edit_text(f"❌ 오디오 다운로드 실패: {e}")
        return

    transcribed = await fp.extract_audio_text(file_bytes, filename)
    await _process_and_reply(update, text_content=transcribed, status_msg=status_msg)


async def _process_file_bytes(
    update: Update,
    status_msg,
    file_bytes: bytes,
    filename: str,
    file_type: str,
) -> None:
    """파일 bytes를 처리하고 결과 전송."""
    text_content = ""
    image_list: list[tuple[str, str]] = []

    try:
        if file_type == "image":
            mime = fp.get_image_mime_type(filename)
            b64, mime = fp.image_to_base64(file_bytes, mime)
            image_list = [(b64, mime)]
            await status_msg.edit_text("🖼 이미지 분석 중 (Claude Vision)...")

        elif file_type == "pdf":
            await status_msg.edit_text("📄 PDF 텍스트 추출 중...")
            text_content, pdf_images = fp.extract_from_pdf(file_bytes)
            if pdf_images:
                await status_msg.edit_text("📄 스캔 PDF → 이미지 분석 중...")
                image_list = [fp.image_to_base64(img, "image/png") for img in pdf_images]

        elif file_type == "hwp":
            await status_msg.edit_text("📝 한글(HWP) 파일 변환 중...")
            text_content = fp.extract_from_hwp(file_bytes)
            if not text_content:
                await status_msg.edit_text("❌ HWP 파일 변환 실패. LibreOffice가 설치되어 있는지 확인하세요.")
                return

        elif file_type == "docx":
            await status_msg.edit_text("📃 Word 문서 분석 중...")
            text_content = fp.extract_from_docx(file_bytes)

        elif file_type == "txt":
            text_content = fp.extract_from_txt(file_bytes)

        elif file_type == "audio":
            await status_msg.edit_text("🎵 음성 변환 중...")
            text_content = await fp.extract_audio_text(file_bytes, filename)

        else:
            await status_msg.edit_text(f"❌ 지원하지 않는 파일 형식: {filename}")
            return

    except Exception as e:
        await status_msg.edit_text(f"❌ 파일 처리 오류: {e}")
        return

    await status_msg.edit_text("🤖 AI 분석 중...")
    await _process_and_reply(update, text_content, image_list, status_msg)


async def _process_and_reply(
    update: Update,
    text_content: str = "",
    image_list: list = None,
    status_msg=None,
) -> None:
    """AI 분석 후 결과를 저장하고 메시지로 답변."""
    image_list = image_list or []

    try:
        if image_list and text_content:
            result = await ai.extract_schedules_from_mixed(text_content, image_list)
        elif image_list:
            result = await ai.extract_schedules_from_images(image_list)
        else:
            result = await ai.extract_schedules_from_text(text_content)
    except Exception as e:
        msg = f"❌ AI 분석 실패: {e}"
        if status_msg:
            await status_msg.edit_text(msg)
        else:
            await update.message.reply_text(msg)
        return

    events = result.get("events", [])
    tasks = result.get("tasks", [])

    # 결과 메시지 포맷
    formatted = ai.format_result_message(result)

    # 통합 저장 (병렬)
    save_results = {"google": "⬜", "notion": "⬜", "kakao": "⬜"}

    async def save_google():
        if events:
            try:
                await google_calendar.save_events(events)
                save_results["google"] = "✅"
            except Exception as e:
                save_results["google"] = f"❌({e})"
        else:
            save_results["google"] = "➖"

    async def save_notion():
        if tasks:
            try:
                await notion_client.save_tasks(tasks)
                save_results["notion"] = "✅"
            except Exception as e:
                save_results["notion"] = f"❌({e})"
        else:
            save_results["notion"] = "➖"

    async def save_kakao():
        try:
            ok = await kakao.send_schedule_summary(result)
            save_results["kakao"] = "✅" if ok else "❌"
        except Exception as e:
            save_results["kakao"] = f"❌({e})"

    await asyncio.gather(save_google(), save_notion(), save_kakao())

    save_line = (
        f"\n💾 *저장*: "
        f"Google캘린더 {save_results['google']} | "
        f"Notion {save_results['notion']} | "
        f"카카오 {save_results['kakao']}"
    )

    final_msg = formatted + save_line

    if status_msg:
        await status_msg.edit_text(final_msg, parse_mode=ParseMode.MARKDOWN)
    else:
        await update.message.reply_text(final_msg, parse_mode=ParseMode.MARKDOWN)
