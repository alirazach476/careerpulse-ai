"""Safe reading of an uploaded resume: PDF, DOCX or TXT. The file type is checked from the file's own first bytes (not the name), size and page limits apply,
encrypted or scanned files are refused with a reason. No OCR is built, so a scanned PDF without text is not read."""
from __future__ import annotations

import io
import re
import zipfile

MAX_BYTES = 2 * 1024 * 1024
MAX_PAGES = 12
MAX_CHARS = 30000


class ResumeError(ValueError):
    pass


def sniff(data: bytes) -> str:
    if data[:5] == b"%PDF-": return "pdf"
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if "word/document.xml" in z.namelist(): return "docx"
        except zipfile.BadZipFile: pass
        raise ResumeError("This zip file is not a Word document.")
    if b"\x00" not in data[:4096]:
        try: data[:4096].decode("utf-8"); return "txt"
        except UnicodeDecodeError: pass
    raise ResumeError("Only PDF, DOCX and plain text (UTF-8) files are accepted.")


_ENGINE = None


def ocr_pdf(data: bytes) -> str:
    """Renders each page (at most MAX_PAGES) and reads it with RapidOCR (ONNX models, runs on this computer, nothing is sent out). OCR can misread characters:
    the profile page tells the user to check what was read."""
    global _ENGINE
    try:
        import numpy as np
        import pypdfium2 as pdfium
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as e: raise ResumeError("This looks like a scan, and the OCR tools are not installed.") from e
    if _ENGINE is None: _ENGINE = RapidOCR()
    pdf = pdfium.PdfDocument(data); lines: list[str] = []
    try:
        for i in range(min(len(pdf), MAX_PAGES)):
            img = np.array(pdf[i].render(scale=2.2).to_pil().convert("RGB"))
            res, _ = _ENGINE(img)
            if res:   # each item: [box, text, score]; keep reading order by top then left
                for _box, txt, score in sorted(res, key=lambda r: (round(r[0][0][1] / 12), r[0][0][0])):
                    if float(score) >= 0.5: lines.append(txt)
    except Exception as e: raise ResumeError("The scanned PDF could not be read.") from e
    return "\n".join(lines)


def read(filename: str, data: bytes) -> tuple[str, str]:
    """Returns (text, kind). Raises ResumeError with a message that can be shown to the user."""
    if not data: raise ResumeError("The file is empty.")
    if len(data) > MAX_BYTES: raise ResumeError(f"The file is larger than {MAX_BYTES // 1024 // 1024} MB.")
    kind = sniff(data)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ("pdf", "docx", "txt") or (ext != kind): raise ResumeError(f"The file name says .{ext or '?'} but the content is {kind.upper()}. Rename it or save it again.")
    if kind == "pdf":
        from pypdf import PdfReader
        try:
            r = PdfReader(io.BytesIO(data))
            if r.is_encrypted: raise ResumeError("The PDF is password protected.")
            if len(r.pages) > MAX_PAGES: raise ResumeError(f"The PDF has more than {MAX_PAGES} pages.")
            text = "\n".join((p.extract_text() or "") for p in r.pages)
        except ResumeError: raise
        except Exception as e: raise ResumeError("The PDF could not be read.") from e
        if len(text.strip()) < 80:   # a scan: read the page images with OCR
            text = ocr_pdf(data)
            if len(text.strip()) < 80: raise ResumeError("No readable text was found, even with OCR. Upload a clearer scan, a text-based PDF, a DOCX or a TXT.")
            kind = "pdf-ocr"
    elif kind == "docx":
        from docx import Document
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if sum(i.file_size for i in z.infolist()) > 30 * 1024 * 1024: raise ResumeError("The document expands to an unusual size.")
            d = Document(io.BytesIO(data))
            text = "\n".join(p.text for p in d.paragraphs) + "\n" + "\n".join(c.text for t in d.tables for row in t.rows for c in row.cells)
        except ResumeError: raise
        except Exception as e: raise ResumeError("The Word document could not be read.") from e
    else:
        try: text = data.decode("utf-8")
        except UnicodeDecodeError as e: raise ResumeError("The text file is not UTF-8.") from e
    text = text.replace("\r\n", "\n").replace("\r", "\n")   # files saved on Windows end lines with \r\n
    text = re.sub(r"[ \t]+", " ", re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)).strip()
    if len(text) < 80: raise ResumeError("The resume has too little text to read.")
    return text[:MAX_CHARS], kind
