# layout_verdict.py — 判定层：纯函数，不碰浏览器、文件系统或环境变量。

"""把「断点清单 + 测量结果」变成失败列表。

分层理由（见 .scratch/layout-probes/spec.md 的 Implementation Decisions）：测量层负责
从浏览器里取回事实，判定层只做比较。这样容差写反、断点取错、比较对象搞混这类错误
可以在不起浏览器的情况下用构造数据问到边界。

输入：
  spec    断点清单（dict，原样来自 test/layout-breaks.json）
  samples 每个断点一条测量结果，形如
          {"width": 1024, "barHeight": 57.0, "barTop": 0.0, "spacerHeight": 57.0,
           "viewportWidth": 1024, "documentWidth": 1024}

输出：
  {"failures": [{invariant, width, expected, actual, tolerance, message}, ...],
   "lines":    [人读的一行一条, ...]}
"""


class UnknownInvariant(ValueError):
    """清单里声明了判定层没实现的判定。宁可报错，也不要静默跳过当成通过。"""


def _bar_height(entry, sample, tolerances):
    expected = float(entry["barHeight"])
    raw = sample.get("barHeight")
    return "条高", "bar-height", expected, None if raw is None else float(raw), \
        float(tolerances.get("heightPx", 1))


# 不变量名 → 从一条测量结果里取出期望/实测的函数。票 03 在这里加另外三条。
CHECKS = {
    "bar-height": _bar_height,
}


def judge(spec, samples):
    """返回 {"failures": [...], "lines": [...]}。纯函数：同样输入必得同样输出。"""
    tolerances = spec.get("tolerance") or {}
    invariants = spec.get("invariants") or ["bar-height"]

    unknown = [name for name in invariants if name not in CHECKS]
    if unknown:
        raise UnknownInvariant("判定层没有实现这些判定：" + "、".join(unknown))

    measured = {}
    for sample in samples or []:
        measured[int(sample["width"])] = sample

    failures = []
    lines = []
    for entry in spec.get("breaks") or []:
        width = int(entry["width"])
        sample = measured.get(width)
        for name in invariants:
            label, invariant, expected, actual, tolerance = CHECKS[name](entry, sample or {}, tolerances)
            if sample is None or actual is None:
                failure = {
                    "invariant": invariant,
                    "width": width,
                    "expected": expected,
                    "actual": None,
                    "tolerance": tolerance,
                    "message": "%s @%dpx：清单声明了这个断点，但没有测到" % (label, width),
                }
            else:
                diff = actual - expected
                if abs(diff) <= tolerance:
                    lines.append("  ok   %s @%dpx：%.2fpx" % (label, width, actual))
                    continue
                failure = {
                    "invariant": invariant,
                    "width": width,
                    "expected": expected,
                    "actual": round(actual, 2),
                    "tolerance": tolerance,
                    "message": "%s @%dpx：期望 %g，实测 %.2f（差 %+.1fpx，容差 ±%gpx）"
                               % (label, width, expected, actual, diff, tolerance),
                }
            failures.append(failure)
            lines.append("  FAIL " + failure["message"])

    return {"failures": failures, "lines": lines}
