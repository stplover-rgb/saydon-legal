"""
파일 형식별 텍스트 추출 모듈.
지원 형식: PDF, 이미지(JPG/PNG/WEBP), HWP, DOCX, TXT, 음성(OGG/MP3)
"""
import io
import os
import base64
import subprocess
import tempfile
import chardet
from pathlib import Path
from typing import Optional


def detect_encoding(raw: bytes) -> str:
    result = chardet.detect(raw)
    return result.get("encoding") or "utf-8"


def extract_from_txt(file_bytes: bytes) -> str:
    encoding = detect_encoding(file_bytes)
    return file_bytes.decode(encoding, errors="replace")


def extract_from_pdf(file_bytes: bytes) -> tuple[str, Optional[list[bytes]]]:
    """텍스트 PDF는 텍스트 반환, 스캔 PDF는 페이지 이미지 리스트 반환."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        pages_text = []
        for page in reader.pages:
            text = page.extract_text() or ""
            pages_text.append(text)
        full_text = "\n".join(pages_text).strip()
        if len(full_text) > 50:
            return full_text, None
    except Exception:
        pass

    # 스캔 PDF: 첫 5페이지를 이미지로 변환하여 반환
    images = _pdf_to_images(file_bytes, max_pages=5)
    return "", images


def _pdf_to_images(file_bytes: bytes, max_pages: int = 5) -> list[bytes]:
    """PDF 페이지를 PNG 이미지 bytes 리스트로 변환."""
    try:
        import fitz  # PyMuPDF (선택적 의존성)
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        images = []
        for i, page in enumerate(doc):
            if i >= max_pages:
                break
            pix = page.get_pixmap(dpi=150)
            images.append(pix.tobytes("png"))
        return images
    except ImportError:
        pass

    # fallback: pdftoppm 시스템 명령어 사용
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = os.path.join(tmpdir, "input.pdf")
            with open(pdf_path, "wb") as f:
                f.write(file_bytes)
            subprocess.run(
                ["pdftoppm", "-r", "150", "-png", "-l", str(max_pages), pdf_path, os.path.join(tmpdir, "page")],
                check=True, capture_output=True
            )
            images = []
            for img_file in sorted(Path(tmpdir).glob("page-*.png"))[:max_pages]:
                images.append(img_file.read_bytes())
            return images
    except Exception:
        return []


def extract_from_docx(file_bytes: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(file_bytes))
    lines = []
    for para in doc.paragraphs:
        if para.text.strip():
            lines.append(para.text)
    # 테이블 내용도 추출
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def extract_from_hwp(file_bytes: bytes) -> str:
    """HWP 파일에서 텍스트 추출. pyhwp → LibreOffice 순서로 시도."""
    # 1차: pyhwp
    try:
        from hwp5.hwp5txt import main as hwp5txt_main
        with tempfile.TemporaryDirectory() as tmpdir:
            hwp_path = os.path.join(tmpdir, "input.hwp")
            txt_path = os.path.join(tmpdir, "output.txt")
            with open(hwp_path, "wb") as f:
                f.write(file_bytes)
            hwp5txt_main([hwp_path, txt_path])
            if os.path.exists(txt_path):
                raw = Path(txt_path).read_bytes()
                return raw.decode(detect_encoding(raw), errors="replace")
    except Exception:
        pass

    # 2차 fallback: LibreOffice headless 변환
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            hwp_path = os.path.join(tmpdir, "input.hwp")
            with open(hwp_path, "wb") as f:
                f.write(file_bytes)
            result = subprocess.run(
                ["libreoffice", "--headless", "--convert-to", "txt:Text", "--outdir", tmpdir, hwp_path],
                capture_output=True, timeout=30
            )
            txt_path = os.path.join(tmpdir, "input.txt")
            if os.path.exists(txt_path):
                raw = Path(txt_path).read_bytes()
                return raw.decode(detect_encoding(raw), errors="replace")
    except Exception:
        pass

    return ""


def image_to_base64(image_bytes: bytes, mime_type: str = "image/jpeg") -> tuple[str, str]:
    """이미지 bytes를 base64 문자열과 MIME 타입으로 반환."""
    b64 = base64.standard_b64encode(image_bytes).decode()
    return b64, mime_type


def get_image_mime_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }.get(ext, "image/jpeg")


async def extract_audio_text(file_bytes: bytes, filename: str) -> str:
    """음성 파일을 Whisper API로 텍스트 변환."""
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        ext = Path(filename).suffix or ".ogg"
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name
        try:
            with open(tmp_path, "rb") as audio_file:
                transcript = await client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    language="ko"
                )
            return transcript.text
        finally:
            os.unlink(tmp_path)
    except Exception as e:
        return f"[음성 변환 실패: {e}]"


def classify_file(filename: str, mime_type: str = "") -> str:
    """파일명/MIME 타입으로 처리 유형 분류."""
    ext = Path(filename).suffix.lower()
    if ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"):
        return "image"
    if ext == ".pdf":
        return "pdf"
    if ext in (".hwp", ".hwpx"):
        return "hwp"
    if ext in (".docx", ".doc"):
        return "docx"
    if ext in (".txt", ".md", ".csv"):
        return "txt"
    if ext in (".ogg", ".mp3", ".m4a", ".wav", ".opus"):
        return "audio"
    if "image" in mime_type:
        return "image"
    if "pdf" in mime_type:
        return "pdf"
    if "audio" in mime_type or "ogg" in mime_type:
        return "audio"
    return "unknown"
