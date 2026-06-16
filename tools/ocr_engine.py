"""OCR 引擎：优先复用已有 txt，缺失页尝试 Tesseract / EasyOCR"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from .config import OCR_DIR, PAGES_DIR


def _env_for_ocr() -> dict:
    env = os.environ.copy()
    env.update({
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "KMP_DUPLICATE_LIB_OK": "TRUE",
    })
    return env


def find_tesseract() -> str | None:
    for cmd in ("tesseract", "/opt/homebrew/bin/tesseract", "/usr/local/bin/tesseract"):
        if shutil.which(cmd):
            return cmd
    return None


def ocr_with_tesseract(image_path: Path, tesseract: str) -> str:
    result = subprocess.run(
        [tesseract, str(image_path), "stdout", "-l", "chi_sim+eng", "--psm", "6"],
        capture_output=True,
        text=True,
        env=_env_for_ocr(),
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "tesseract failed")
    return result.stdout


def ocr_with_easyocr(image_path: Path) -> str:
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    import easyocr

    reader = easyocr.Reader(["ch_sim", "en"], gpu=False, verbose=False)
    lines = reader.readtext(str(image_path), detail=0, paragraph=False)
    return "\n".join(lines)


def ocr_page(pdf_page: int, force: bool = False) -> str:
    OCR_DIR.mkdir(parents=True, exist_ok=True)
    out = OCR_DIR / f"page_{pdf_page:03d}.txt"
    if out.exists() and not force:
        return out.read_text(encoding="utf-8")

    image = PAGES_DIR / f"page_{pdf_page:03d}.jpg"
    if not image.exists():
        image = PAGES_DIR / f"page_{pdf_page:03d}.png"
    if not image.exists():
        raise FileNotFoundError(f"缺少页面图片: page_{pdf_page:03d}")

    text = ""
    tess = find_tesseract()
    if tess:
        try:
            text = ocr_with_tesseract(image, tess)
        except Exception:
            text = ""

    if not text.strip():
        try:
            text = ocr_with_easyocr(image)
        except Exception as exc:
            raise RuntimeError(f"page_{pdf_page:03d} OCR 失败: {exc}") from exc

    out.write_text(text.strip() + "\n", encoding="utf-8")
    return text


def ocr_pages(pages: list[int], force: bool = False) -> dict[int, str]:
    results = {}
    for i, p in enumerate(pages, 1):
        results[p] = ocr_page(p, force=force)
        if i % 20 == 0:
            print(f"  OCR 进度 {i}/{len(pages)}")
    return results


def load_ocr_text(pdf_pages: list[int]) -> str:
    chunks = []
    for p in pdf_pages:
        path = OCR_DIR / f"page_{p:03d}.txt"
        if not path.exists():
            chunks.append(ocr_page(p))
        else:
            chunks.append(path.read_text(encoding="utf-8"))
    return "\n".join(chunks)


def clean_ocr_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # 去掉页眉页脚常见噪声
    text = re.sub(r"^钻井井控与井下作业井控习题集\s*$", "", text, flags=re.M)
    text = re.sub(r"^井控基础知识复习题\s*$", "", text, flags=re.M)
    text = re.sub(r"^参考答案\s*$", "", text, flags=re.M)
    text = re.sub(r"^[—\-–]\s*\d+\s*[—\-–]\s*$", "", text, flags=re.M)
    text = re.sub(r"^\d{1,3}\s*$", "", text, flags=re.M)
    # OCR 常见误识别
    repl = {
        "并眼": "井眼", "并内": "井内", "并底": "井底", "并控": "井控",
        "并涌": "井涌", "并漏": "井漏", "钻并": "钻井", "泵人": "泵入",
        "侵人": "侵入", "进人": "进入", "关并": "关井", "开并": "开井",
        "g/cm²": "g/cm³", "Gm": "Gm", "po-": "Po-",
    }
    for a, b in repl.items():
        text = text.replace(a, b)
    return text.strip()
