"""从 OCR 文本解析结构化习题"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .config import SECTION_PATTERNS
from .ocr_engine import clean_ocr_text


@dataclass
class Question:
    text: str
    options: list[str] = field(default_factory=list)
    blanks: int = 0


SECTION_RE = re.compile(
    r"^[一二三四五六七八九十百]+[、．.]\s*(.+?)(?:[（(].*?[）)])?\s*$",
    re.M,
)


def detect_section_type(header: str) -> str | None:
    h = header.replace(" ", "")
    for typ, pat in SECTION_PATTERNS.items():
        if re.search(pat, h):
            return typ
    return None


def split_sections(text: str) -> list[tuple[str, str]]:
    """返回 [(section_type, body_text), ...]"""
    text = clean_ocr_text(text)
    matches = list(SECTION_RE.finditer(text))
    if not matches:
        return []

    sections = []
    for i, m in enumerate(matches):
        header = m.group(1).strip()
        typ = detect_section_type(header)
        if not typ:
            continue
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append((typ, body))
    return sections


def _split_numbered_blocks(body: str) -> list[str]:
    """按题号切分块"""
    body = re.sub(r"\n+", "\n", body.strip())
    # 匹配行首题号
    parts = re.split(r"(?m)(?=^\d+[\.．、]\s*)", body)
    blocks = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        if re.match(r"^\d+[\.．、]", p):
            blocks.append(p)
        elif blocks:
            blocks[-1] += "\n" + p
        else:
            blocks.append(p)
    return blocks


def _extract_options(block: str) -> tuple[str, list[str]]:
    """从单选/多选块提取题干和选项"""
    # 先把连在一起的选项拆开: B.xxxC.yyy
    block = re.sub(
        r"([A-D][\.．、\)）][^\nA-D]*?)(?=[A-D][\.．、\)）])",
        r"\1\n",
        block,
    )
    lines = block.split("\n")
    stem_lines = []
    options = []
    opt_re = re.compile(r"^([A-D])[\.．、\)）]\s*(.+)$")

    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 去掉题号前缀
        line = re.sub(r"^\d+[\.．、]\s*", "", line)
        m = opt_re.match(line)
        if m:
            options.append(f"{m.group(1)}. {m.group(2).strip()}")
        elif not options:
            stem_lines.append(line)
        else:
            # 选项续行
            options[-1] += line

    stem = " ".join(stem_lines).strip()
    stem = re.sub(r"\s+", " ", stem)
    return stem, options


def parse_single(body: str) -> list[Question]:
    questions = []
    for block in _split_numbered_blocks(body):
        stem, options = _extract_options(block)
        if stem:
            questions.append(Question(text=stem, options=options))
    return questions


def parse_judge(body: str) -> list[Question]:
    questions = []
    for block in _split_numbered_blocks(body):
        text = re.sub(r"^\d+[\.．、]\s*", "", block)
        text = re.sub(r"[（(]\s*[）)]\s*$", "", text)
        text = re.sub(r"[\(（]\s*$", "", text)
        text = re.sub(r"[\)）]\s*$", "", text)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > 4:
            questions.append(Question(text=text))
    return questions


def parse_fill(body: str) -> list[Question]:
    questions = []
    for block in _split_numbered_blocks(body):
        text = re.sub(r"^\d+[\.．、]\s*", "", block)
        text = text.strip()
        blanks = len(re.findall(r"_{2,}|——+|—{2,}|……+|\.{3,}", text))
        if blanks == 0:
            blanks = max(1, text.count(" ") // 3)  # 启发式
        if len(text) > 3:
            questions.append(Question(text=text, blanks=blanks or 1))
    return questions


def parse_short_or_calc(body: str) -> list[Question]:
    questions = []
    for block in _split_numbered_blocks(body):
        text = re.sub(r"^\d+[\.．、]\s*", "", block)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) > 2:
            questions.append(Question(text=text))
    return questions


PARSERS = {
    "single": parse_single,
    "multi": parse_single,
    "judge": parse_judge,
    "fill": parse_fill,
    "short": parse_short_or_calc,
    "calc": parse_short_or_calc,
}


def parse_section(section_type: str, body: str) -> list[Question]:
    parser = PARSERS.get(section_type)
    if not parser:
        return []
    return parser(body)


def align_to_answer_count(questions: list[Question], expected: int, section_type: str) -> list[Question]:
    """按答案数量校准题目列表"""
    if expected <= 0:
        return questions
    if len(questions) == expected:
        return questions
    if len(questions) > expected and section_type in ("single", "multi", "judge"):
        return questions[:expected]
    if len(questions) < expected and section_type == "judge":
        # 判断题 OCR 常合并行，尝试按句号再拆
        merged = " ".join(q.text for q in questions)
        parts = re.split(r"(?<=[。；;])\s*(?=\d+[\.．、]|)", merged)
        extra = []
        for p in parts:
            p = re.sub(r"^\d+[\.．、]\s*", "", p).strip()
            if len(p) > 6:
                extra.append(Question(text=p))
        if len(extra) >= expected:
            return extra[:expected]
    return questions


def section_to_dict(section_type: str, questions: list[Question]) -> dict:
    items = []
    for i, q in enumerate(questions, 1):
        item = {"no": i, "text": q.text}
        if q.options:
            item["options"] = q.options
        if section_type == "fill" and q.blanks:
            item["blanks"] = q.blanks
        items.append(item)
    return {"type": section_type, "questions": items}
