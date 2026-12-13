# layout_verdict.py — 判定层：纯函数，不碰浏览器、文件系统或环境变量。

"""把「断点清单 + 测量结果」变成失败列表。

分层理由：测量层负责从浏览器里取回事实，判定层只做比较。这样容差写反、断点取错、
比较对象搞混这类错误可以在不起浏览器的情况下用构造数据问到边界——浏览器一绿就绿，
这些错误在端到端跑一遍里看不出来。

输入：
  spec    断点清单（dict，原样来自 test/layout-breaks.json）
  samples 每个断点一条测量结果，形如
          {"width": 1024, "barHeight": 57.0, "barTop": 0.0, "spacerHeight": 57.0,
           "viewportWidth": 1024, "documentWidth": 1024}

输出：
  {"failures": [{invariant, width, expected, actual, tolerance, message}, ...],
   "lines":    [人读的一行一条, ...]}

清单的格式错误（缺期望值、缺容差、写了没实现的判定）一律抛 UnknownInvariant：
探针把它当环境错误（退 2），而不是伪装成断言失败（退 1）。
"""


class UnknownInvariant(ValueError):
    """清单要求了判定层做不了的事。宁可报错，也不要静默跳过当成通过。"""


def _tolerance(tolerances, key):
    if key not in tolerances:
        raise UnknownInvariant("清单的 tolerance 缺少 " + key)
    return float(tolerances[key])


def _expected(entry, key, width):
    if key not in entry:
        raise UnknownInvariant("清单里 %spx 的断点没有 %s" % (width, key))
    return float(entry[key])


# 每条判定的返回五元组按位置是：(人读名字, 不变量名, 期望, 实测, 容差)。
def _bar_height(entry, sample, tolerances, width):
    raw = sample.get("barHeight")
    return "条高", "bar-height", _expected(entry, "barHeight", width), \
        None if raw is None else float(raw), _tolerance(tolerances, "heightPx")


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
            label, invariant, expected, actual, tolerance = \
                CHECKS[name](entry, sample or {}, tolerances, width)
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
                # 闭区间：差值恰好等于容差算通过（容差是「最多差这么多」）。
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
