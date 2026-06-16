#!/usr/bin/env python3
"""
井控习题集 · 完整转换工具

流程: OCR(可选) → 文本解析 → 与 answers.json 对齐 → 输出 questions.json

用法:
  python3 tools/convert.py                  # 完整转换
  python3 tools/convert.py --ocr-missing    # 仅补 OCR 缺失页
  python3 tools/convert.py --chapter ch07    # 仅转换指定章
  python3 tools/convert.py --report         # 输出校验报告
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.config import PDF_OFFSET, QUESTION_CHAPTER_IDS, OUTPUT_DIR
from tools.ocr_engine import load_ocr_text, ocr_page
from tools.parser import align_to_answer_count, parse_section, section_to_dict, split_sections
from tools.validator import ValidationReport, validate_chapter


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def chapter_meta_map(chapters_json: dict) -> dict[str, dict]:
    mapping = {}
    for sec in chapters_json["sections"]:
        for ch in sec["chapters"]:
            mapping[ch["id"]] = ch
    return mapping


def pdf_pages_for_chapter(ch: dict) -> list[int]:
    return list(range(ch["bookStart"] + PDF_OFFSET, ch["bookEnd"] + PDF_OFFSET + 1))


def convert_chapter(ch_id: str, ch_meta: dict, answer_ch: dict) -> tuple[dict, list]:
    pdf_pages = pdf_pages_for_chapter(ch_meta)
    raw = load_ocr_text(pdf_pages)
    sections_raw = split_sections(raw)

    # 若章节首页无标准板块头（如续页），整章当作连续内容按答案结构切
    parsed_sections = []
    ans_sections = answer_ch["sections"]

    if sections_raw:
        # 按出现顺序与答案 section 类型对齐
        type_queue = [s["type"] for s in ans_sections]
        used = [False] * len(type_queue)

        for typ, body in sections_raw:
            qs = parse_section(typ, body)
            # 找第一个未使用且类型匹配的答案 section
            target_idx = None
            for i, t in enumerate(type_queue):
                if not used[i] and t == typ:
                    target_idx = i
                    break
            if target_idx is None:
                for i, u in enumerate(used):
                    if not u:
                        target_idx = i
                        break
            if target_idx is not None:
                expected = len(ans_sections[target_idx]["answers"])
                qs = align_to_answer_count(qs, expected, typ)
                parsed_sections.append((target_idx, section_to_dict(typ, qs)))
                used[target_idx] = True

        # 按答案 section 顺序排列
        ordered = [None] * len(ans_sections)
        for idx, sec in parsed_sections:
            ordered[idx] = sec
        # 填充缺失 section
        final_sections = []
        for i, ans in enumerate(ans_sections):
            if ordered[i]:
                final_sections.append(ordered[i])
            else:
                final_sections.append({"type": ans["type"], "questions": []})
    else:
        # 无板块头：整章文本按答案结构暴力切分（综合试卷常见）
        final_sections = []
        remaining = clean_and_flat(raw)
        for ans in ans_sections:
            typ = ans["type"]
            expected = len(ans["answers"])
            chunk, remaining = take_questions_from_flat(remaining, typ, expected)
            final_sections.append(section_to_dict(typ, chunk))

    chapter_out = {
        "id": ch_id,
        "title": ch_meta.get("title") or answer_ch.get("title", ch_id),
        "bookStart": ch_meta["bookStart"],
        "bookEnd": ch_meta["bookEnd"],
        "sections": final_sections,
    }
    reports = validate_chapter(ch_id, final_sections, ans_sections)
    return chapter_out, reports


def clean_and_flat(text: str) -> str:
    from tools.ocr_engine import clean_ocr_text
    return clean_ocr_text(text)


def take_questions_from_flat(text: str, section_type: str, expected: int):
    from tools.parser import PARSERS, Question, align_to_answer_count

    parser = PARSERS.get(section_type, lambda x: [])
    qs = parser(text)
    qs = align_to_answer_count(qs, expected, section_type)
    used_len = min(len(text), sum(len(q.text) + 20 for q in qs))
    return qs, text[used_len:]


def ocr_missing_question_pages(chapters_json: dict) -> None:
    meta = chapter_meta_map(chapters_json)
    pages = set()
    for cid in QUESTION_CHAPTER_IDS:
        if cid in meta:
            pages.update(pdf_pages_for_chapter(meta[cid]))
    missing = [p for p in sorted(pages) if not (ROOT / "ocr" / f"page_{p:03d}.txt").exists()]
    print(f"需 OCR 的习题页: {len(missing)} 页")
    for i, p in enumerate(missing, 1):
        print(f"  OCR page_{p:03d} ({i}/{len(missing)})")
        ocr_page(p)
    print("OCR 完成")


def regenerate_data_js(questions: dict, chapters_json: dict, answers: dict) -> None:
    payload = {
        "META": {k: v for k, v in chapters_json.items() if k != "sections"},
        "SECTIONS": chapters_json["sections"],
        "ANSWERS": answers,
        "QUESTIONS": questions,
    }
    out = ROOT / "js" / "data.js"
    out.write_text(
        "/* 井控习题数据 - 自动生成，请勿手改 */\nwindow.WELL_CONTROL_DATA = "
        + json.dumps(payload, ensure_ascii=False)
        + ";\n",
        encoding="utf-8",
    )
    print(f"已更新 {out} ({out.stat().st_size // 1024} KB)")


def main():
    ap = argparse.ArgumentParser(description="井控习题集 OCR → 结构化 JSON 转换工具")
    ap.add_argument("--ocr-missing", action="store_true", help="仅补 OCR 缺失页")
    ap.add_argument("--chapter", help="仅转换指定章节 ID，如 ch07")
    ap.add_argument("--report", action="store_true", help="打印详细校验报告")
    ap.add_argument("--force-ocr", action="store_true", help="强制重新 OCR")
    args = ap.parse_args()

    chapters_json = load_json(ROOT / "data" / "chapters.json")
    answers = load_json(ROOT / "data" / "answers.json")
    meta = chapter_meta_map(chapters_json)
    ans_map = {c["id"]: c for c in answers["chapters"]}

    if args.ocr_missing or args.force_ocr:
        if args.force_ocr:
            for cid in QUESTION_CHAPTER_IDS:
                if cid in meta:
                    for p in pdf_pages_for_chapter(meta[cid]):
                        ocr_page(p, force=True)
        else:
            ocr_missing_question_pages(chapters_json)
        if args.ocr_missing and not args.chapter:
            return

    target_ids = [args.chapter] if args.chapter else sorted(
        cid for cid in QUESTION_CHAPTER_IDS if cid in ans_map
    )

    all_chapters = []
    report = ValidationReport()

    for cid in target_ids:
        if cid not in meta or cid not in ans_map:
            print(f"跳过未知章节: {cid}")
            continue
        print(f"转换 {cid} {meta[cid]['title']} ...")
        ch_out, reps = convert_chapter(cid, meta[cid], ans_map[cid])
        all_chapters.append(ch_out)
        report.sections.extend(reps)

    questions_out = {"chapters": all_chapters}
    out_path = OUTPUT_DIR / "questions.json"
    out_path.write_text(json.dumps(questions_out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已写入 {out_path}")

    report_path = OUTPUT_DIR / "convert_report.txt"
    report_path.write_text(report.summary(), encoding="utf-8")
    print(report.summary())

    if args.report:
        print("\n--- 详细报告 ---")
        for s in report.sections:
            mark = "✓" if s.status == "ok" else "!"
            print(f"{mark} {s.chapter_id:8} {s.section_type:8} {s.parsed:4}/{s.expected}")

    regenerate_data_js(questions_out, chapters_json, answers)
    print("\n下一步: 刷新网页即可看到文字版习题")


if __name__ == "__main__":
    main()
