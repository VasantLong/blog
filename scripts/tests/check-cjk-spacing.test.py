#!/usr/bin/env python3
"""中英文空格检查的构造数据自测：红绿与跳过规则。"""
import pathlib
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
CHECK = ROOT / "scripts" / "check-cjk-spacing.py"

passed = 0
failed = 0


def ok(label):
    global passed
    passed += 1
    print("  ok   " + label)


def no(label, detail=""):
    global failed
    failed += 1
    print("  FAIL " + label)
    if detail:
        for line in str(detail).splitlines():
            print("       " + line)


def run(target):
    proc = subprocess.run(
        [sys.executable, str(CHECK), str(target)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.returncode, proc.stdout + proc.stderr


CLEAN = """---
title: "中文 English 标题也被检查"
draft: false
---

# 中文标题

中文English混排，2027年秋，30秒，vivo Y93与GitHub Actions内部空格保留。

`中文 English` 行内代码跳过。

```text
中文 English 代码块跳过
```

[文档](https://example.com/home/alice) 与 <a href="https://example.com/x" title="中文 English">链接</a>。

中文<a href="https://example.com/a">English</a>混排：HTML标签本身不插入空格。

见 https://example.com/a 这个，以及裸URL不误报。

[ref]: https://example.com/home/alice "中文 English"
"""

with tempfile.TemporaryDirectory(prefix="cjk-spacing-test-") as tmp:
    tmp_path = pathlib.Path(tmp)

    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "ok.md").write_text(
        CLEAN.replace('title: "中文 English 标题也被检查"', 'title: "中文English标题也被检查"'),
        encoding="utf-8",
    )
    code, out = run(clean)
    if code == 0:
        ok("中英文混排、数字、代码块、行内代码、URL 与 HTML 标签等合法写法通过")
    else:
        no("合法写法应当通过（退出码 %d）" % code, out)

    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "bad.md").write_text(
        "第一行\n中文 English 混排\nEnglish 中文\n数量 123个\n", encoding="utf-8"
    )
    code, out = run(bad)
    if code == 1:
        ok("中英文/数字之间的空格判红（退出码 1）")
    else:
        no("空格违规应当返回退出码 1（实际 %d）" % code, out)
    detail_lines = [line for line in out.splitlines() if "bad.md:" in line]
    if len(detail_lines) == 4:
        ok("四处违规全部点名（两处双向混排各计命中）")
    else:
        no("应当报告 4 处违规，实际 %d 处" % len(detail_lines), out)
    if all((":%d:" % n) in out for n in (2, 3, 4)):
        ok("违规输出带行号（第 2/3/4 行）")
    else:
        no("违规输出缺少行号", out)
    if "中文 English" in out:
        ok("违规输出给出命中的原文片段")
    else:
        no("违规输出没有给出命中片段", out)

    published = tmp_path / "published"
    published.mkdir()
    (published / "draft.md").write_text(
        "---\ntitle: \"x\"\ndraft: false\n---\n\n中文 English\n", encoding="utf-8"
    )
    code, out = run(published)
    if code == 1:
        ok("draft: false 的文章会被检查")
    else:
        no("draft: false 的违规应当判红（退出码 %d）" % code, out)

    double = tmp_path / "double"
    double.mkdir()
    (double / "dj.md").write_text("把 B 站\n", encoding="utf-8")
    code, out = run(double)
    detail_lines = [line for line in out.splitlines() if "dj.md:" in line]
    if code == 1 and len(detail_lines) == 2:
        ok("夹在英文两边时两侧空格分别计数（把 B 站两处）")
    else:
        no(
            "应当报告 2 处（把 B 站），实际 %d 处（退出码 %d）" % (len(detail_lines), code),
            out,
        )

    draft = tmp_path / "draft"
    draft.mkdir()
    (draft / "wip.md").write_text(
        "---\ntitle: \"x\"\ndraft: true  # WIP\n---\n\n中文 English\n", encoding="utf-8"
    )
    code, out = run(draft)
    if code == 0:
        ok("draft: true 的草稿跳过")
    else:
        no("draft: true 的草稿应当跳过（退出码 %d）" % code, out)

print("\n%d 项通过，%d 项失败" % (passed, failed))
raise SystemExit(0 if failed == 0 else 1)
