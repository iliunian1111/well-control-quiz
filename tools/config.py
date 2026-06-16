"""井控习题集转换工具 - 配置与章节映射"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OCR_DIR = ROOT / "ocr"
PAGES_DIR = ROOT / "pages"
OUTPUT_DIR = DATA_DIR

PDF_OFFSET = 6

SECTION_PATTERNS = {
    "single": r"单项选择|(?<![多])选择题",
    "multi": r"多项选择",
    "judge": r"判断题",
    "fill": r"填空题",
    "short": r"问答题|简答题",
    "calc": r"计算题|核算题",
}

SECTION_HEADERS = [
    (r"^[一二三四五六七八九十]+[、．.]\s*(.+?)[\s（(]*$", "header"),
]

TYPE_LABELS = {
    "single": "单项选择题",
    "multi": "多项选择题",
    "judge": "判断题",
    "fill": "填空题",
    "short": "问答题",
    "calc": "计算题",
}

# 仅转换有练习题答案的章节（不含参考答案册）
QUESTION_CHAPTER_IDS = {
    "ch01", "ch02", "ch03", "ch04", "ch05", "ch06", "ch07", "ch08",
    "ch09", "ch10", "ch11", "ch12", "ch13", "ch14", "ch15",
    "drill-j", "drill-m", "drill-s", "wo-j", "wo-m", "wo-s",
}
