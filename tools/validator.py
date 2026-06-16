"""校验转换结果与 answers.json 的一致性"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SectionReport:
    chapter_id: str
    section_type: str
    expected: int
    parsed: int
    status: str  # ok | short | over | empty


@dataclass
class ValidationReport:
    sections: list[SectionReport] = field(default_factory=list)

    @property
    def ok_count(self) -> int:
        return sum(1 for s in self.sections if s.status == "ok")

    @property
    def total(self) -> int:
        return len(self.sections)

    def summary(self) -> str:
        lines = [
            f"校验完成: {self.ok_count}/{self.total} 个章节板块完全匹配",
        ]
        problems = [s for s in self.sections if s.status != "ok"]
        if problems:
            lines.append(f"需关注 {len(problems)} 处:")
            for p in problems[:30]:
                lines.append(
                    f"  - {p.chapter_id} [{p.section_type}]: "
                    f"解析 {p.parsed} 题 / 答案 {p.expected} 题 ({p.status})"
                )
            if len(problems) > 30:
                lines.append(f"  ... 还有 {len(problems) - 30} 处")
        return "\n".join(lines)


def validate_chapter(chapter_id: str, parsed_sections: list[dict], answer_sections: list[dict]) -> list[SectionReport]:
    reports = []
    for i, ans_sec in enumerate(answer_sections):
        expected = len(ans_sec.get("answers", []))
        if i < len(parsed_sections):
            parsed = len(parsed_sections[i].get("questions", []))
            sec_type = parsed_sections[i].get("type", ans_sec.get("type"))
        else:
            parsed = 0
            sec_type = ans_sec.get("type", "?")

        if parsed == expected:
            status = "ok"
        elif parsed == 0:
            status = "empty"
        elif parsed < expected:
            status = "short"
        else:
            status = "over"

        reports.append(SectionReport(chapter_id, sec_type, expected, parsed, status))
    return reports
