#!/usr/bin/env python3
"""检查 content/**/*.md 正文里中文与英文/数字之间不该有的空格（CI 与 test.sh 调用）。

规则：CJK 与 [A-Za-z0-9] 之间不加空格（如「中文English」「2027年」），纯英文/数字短语内部照常
空格（如「vivo Y93」）。

检查前把不参与排版的片段从可见文本流里摘掉（保持原文位置映射以便报行号）：
HTML 标签、Markdown 链接目标、裸 URL、引用定义行、行内代码、fenced code，
以及不渲染的 draft: true 草稿。
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_TARGETS = [ROOT / "content"]

CJK_CLASS = "\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff"
# 只匹配边界上的空白本身（两侧用环视锚定），这样同一个汉字两侧的空格都能独立命中，
# 「把 B 站」这类单字母夹心写法不会漏掉第二条边界。
SPACING_RE = re.compile(
    rf"(?<=[{CJK_CLASS}])[ \t]+(?=[A-Za-z0-9])|(?<=[A-Za-z0-9])[ \t]+(?=[{CJK_CLASS}])"
)
FENCE_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})")
FRONT_MATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---[ \t]*(?:\n|\Z)", re.DOTALL)
INLINE_CODE_START_RE = re.compile(r"`+")
LINK_TARGET_RE = re.compile(r"\]\([^)\n]*\)")
REF_DEF_RE = re.compile(r"^[ ]{0,3}\[[^\]]+\]:[^\n]*$", re.MULTILINE)
URL_RE = re.compile(r"https?://[^\s<>()\[\]]+")
HTML_TAG_RE = re.compile(r"</?[A-Za-z][^>\n]*>")


def exclude_range(excluded: bytearray, start: int, end: int) -> None:
    excluded[start:end] = b"\x01" * (end - start)


def exclusion_flags(text: str) -> bytearray:
    """标出所有不参与排版检查的字符区间。"""
    excluded = bytearray(len(text))
    exclude_fenced_code(text, excluded)
    exclude_inline_code(text, excluded)
    for regex in (LINK_TARGET_RE, URL_RE, HTML_TAG_RE, REF_DEF_RE):
        for match in regex.finditer(text):
            if not excluded[match.start()]:
                exclude_range(excluded, match.start(), match.end())
    return excluded


def exclude_fenced_code(text: str, excluded: bytearray) -> None:
    offset = 0
    open_char = ""
    open_len = 0
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        if not open_char:
            fence = FENCE_RE.match(body)
            if fence:
                open_char = fence.group(1)[0]
                open_len = len(fence.group(1))
                exclude_range(excluded, offset, offset + len(line))
        else:
            exclude_range(excluded, offset, offset + len(line))
            if re.match(rf"^[ ]{{0,3}}{re.escape(open_char)}{{{open_len},}}[ \t]*$", body):
                open_char = ""
        offset += len(line)


def exclude_inline_code(text: str, excluded: bytearray) -> None:
    index = 0
    while True:
        opening = INLINE_CODE_START_RE.search(text, index)
        if not opening:
            return
        if excluded[opening.start()]:
            index = opening.end()
            continue
        ticks = opening.group(0)
        closing = None
        for candidate in re.finditer(rf"(?<!`){re.escape(ticks)}(?!`)", text[opening.end():]):
            position = opening.end() + candidate.start()
            if not excluded[position]:
                closing = position + len(ticks)
                break
        if closing is None:
            index = opening.end()
            continue
        exclude_range(excluded, opening.start(), closing)
        index = closing


def is_draft(text: str) -> bool:
    front_matter = FRONT_MATTER_RE.match(text)
    if not front_matter:
        return False
    return re.search(r"^draft:\s*true\b", front_matter.group(1), re.MULTILINE | re.IGNORECASE) is not None


def line_column(text: str, index: int) -> tuple[int, int]:
    line = text.count("\n", 0, index) + 1
    last_break = text.rfind("\n", 0, index)
    return line, index - last_break


def display_path(path: pathlib.Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def visible_stream(text: str, excluded: bytearray) -> tuple[str, list[int]]:
    positions: list[int] = []
    chars: list[str] = []
    for index, char in enumerate(text):
        if not excluded[index]:
            positions.append(index)
            chars.append(char)
    return "".join(chars), positions


def boundary_snippet(text: str, start: int, end: int) -> str:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    if line_end == -1:
        line_end = len(text)
    left = start
    while left > line_start and not text[left - 1].isspace():
        left -= 1
    right = end
    while right < line_end and not text[right].isspace():
        right += 1
    return text[left:right]


def spacing_violations(text: str) -> list[tuple[int, int]]:
    """返回 (原文起点, 原文终点)，对应可见文本里 CJK↔[A-Za-z0-9] 间有空格的每次命中。"""
    excluded = exclusion_flags(text)
    visible, positions = visible_stream(text, excluded)
    spans: list[tuple[int, int]] = []
    for match in SPACING_RE.finditer(visible):
        start = positions[match.start()]
        end = positions[match.end() - 1] + 1
        spans.append((start, end))
    return spans


def scan_text(text: str, display: str) -> list[tuple[str, int, int, str]]:
    violations = []
    for start, end in spacing_violations(text):
        line, column = line_column(text, start)
        violations.append((display, line, column, boundary_snippet(text, start, end)))
    return violations


def collect_files(targets: list[pathlib.Path]) -> list[pathlib.Path] | None:
    files: list[pathlib.Path] = []
    for target in targets:
        if target.is_dir():
            files.extend(sorted(target.rglob("*.md")))
        elif target.is_file():
            files.append(target)
        else:
            print("路径不存在：%s" % target, file=sys.stderr)
            return None
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="检查正文里中文与英文/数字之间不该有的空格")
    parser.add_argument(
        "paths", nargs="*", type=pathlib.Path, help="要扫描的目录或文件（默认 content/）"
    )
    args = parser.parse_args()
    targets = args.paths or DEFAULT_TARGETS
    files = collect_files(targets)
    if files is None:
        return 2

    violations: list[tuple[str, int, int, str]] = []
    scanned = 0
    skipped = 0
    for path in files:
        text = path.read_text(encoding="utf-8")
        if is_draft(text):
            skipped += 1
            continue
        scanned += 1
        violations.extend(scan_text(text, display_path(path)))

    if violations:
        print(
            "正文里中文与英文/数字之间有多余空格（%d 处）：" % len(violations),
            file=sys.stderr,
        )
        for display, line, column, snippet in violations:
            print("  %s:%d:%d: \"%s\"" % (display, line, column, snippet), file=sys.stderr)
        print(
            "规则：中文与英文/数字之间不加空格（见 docs/writing.md），期望如「中文English」「2027年」。",
            file=sys.stderr,
        )
        return 1

    suffix = "，跳过 %d 个草稿" % skipped if skipped else ""
    print("中英文空格检查通过（%d 个文件%s）" % (scanned, suffix))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
