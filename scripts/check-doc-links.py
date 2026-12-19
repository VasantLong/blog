#!/usr/bin/env python3
"""检查仓库文档里的相对 Markdown 链接是否落到真实路径（CI 与 test.sh 调用）。"""

from __future__ import annotations

import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROOT_DOCS = [
    "README.md",
    "README.zh-CN.md",
    "AGENTS.md",
    "CONTEXT.md",
    "CODING_STANDARDS.md",
    "NOTICE",
]
INLINE_LINK = re.compile(r'\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
REF_LINK = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(\S+)", re.MULTILINE)
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def strip_code(markdown: str) -> str:
    """去掉围栏代码块与行内代码，避免把示例语法当成真链接。"""
    text = re.sub(r"^```[^\n]*\n[\s\S]*?^```[ \t]*$", "", markdown, flags=re.MULTILINE)
    text = re.sub(r"``[^`]*``", "", text)
    return re.sub(r"`[^`\n]*`", "", text)


def collect_links(markdown: str) -> list[str]:
    body = strip_code(markdown)
    return [m.group(1) for m in INLINE_LINK.finditer(body)] + [
        m.group(1) for m in REF_LINK.finditer(body)
    ]


def doc_files() -> list[Path]:
    files = [ROOT / name for name in ROOT_DOCS if (ROOT / name).exists()]
    files.extend(sorted((ROOT / "docs").rglob("*.md")))
    return files


def main() -> int:
    missing: list[str] = []
    for path in doc_files():
        rel = path.relative_to(ROOT)
        text = path.read_text(encoding="utf-8")
        for raw in collect_links(text):
            target = raw.strip("<>").split("#", 1)[0].split("?", 1)[0]
            if not target or SCHEME.match(target) or target.startswith("/"):
                continue
            resolved = (path.parent / urllib.parse.unquote(target)).resolve()
            if not resolved.exists():
                missing.append(f"{rel} -> {raw}")
    if missing:
        print("相对 Markdown 链接指向不存在的路径：", file=sys.stderr)
        for item in missing:
            print(f"  {item}", file=sys.stderr)
        return 1
    print(f"文档链接检查通过（{len(doc_files())} 个文件）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
