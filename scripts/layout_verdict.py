# layout_verdict.py — 判定层：纯函数，不碰浏览器、文件系统或环境变量。

"""把「断点清单 + 测量结果」变成失败列表。

分层理由：测量层负责从浏览器里取回事实，判定层只做比较。这样容差写反、断点取错、
比较对象搞混这类错误可以在不起浏览器的情况下用构造数据问到边界——浏览器一绿就绿，
这些错误在端到端跑一遍里看不出来。

输入：
  spec    断点清单（dict，原样来自 test/layout-breaks.json）
  samples 每个断点一条测量结果，形如
          {"width": 1024,
           "bar":     {"top": 0.0, "height": 57.0, "bottom": 57.0},
           "spacer":  {"top": 0.0, "height": 57.0, "bottom": 57.0},
           "main":    {"top": 57.0, "height": 2400.0, "bottom": 2457.0},
           "viewport": {"width": 1024, "documentWidth": 1024},
           "barTopAfterScroll": 0.0,
           "scrollable": True, "scrollHeight": 2400.0, "innerHeight": 800.0}

          scrollable 为 False（页面比视口矮、滚不动）时吸顶判定记 skip，不算通过。
          main 是正文容器：占位判定量的是「正文顶边 vs 条底」，不是占位块自己——
          多出一个入流的 header 子元素时，正文会被推下去而占位块不变。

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


def _number(source, key):
    """从一条测量结果里取值；没量到就是 None（由 judge 报「没测到」）。"""
    if not source or key not in source:
        return None
    value = source[key]
    return None if value is None else float(value)


def _spacer_tail(expected, actual, diff, tolerance):
    if diff > 0:
        return "正文顶边比条底低 %.2fpx（正文起点被推低）" % diff
    return "正文顶边比条底高 %.2fpx（正文会被条盖住）" % (-diff,)


def _overflow_tail(expected, actual, diff, tolerance):
    return "文档宽 %.0f > 视口宽 %.0f，出现横向滚动" % (actual, expected)


# 每条判定返回一份描述：怎么取期望/实测、用哪种比较、失败时怎么解释。
#   mode "abs"  两边都不能差太多（|diff| <= tolerance）
#   mode "max"  只禁止偏大（diff <= tolerance），用于「不该出现」的量
def _bar_height(entry, sample, tolerances, width):
    return {
        "label": "条高",
        "invariant": "bar-height",
        "expected": _expected(entry, "barHeight", width),
        "actual": _number(sample.get("bar"), "height"),
        "tolerance": _tolerance(tolerances, "heightPx"),
        "mode": "abs",
        "tail": None,
    }


def _spacer_gap(entry, sample, tolerances, width):
    return {
        "label": "正文顶边贴条底",
        "invariant": "spacer-gap",
        "expected": _number(sample.get("bar"), "bottom"),
        "actual": _number(sample.get("main"), "top"),
        "tolerance": _tolerance(tolerances, "offsetPx"),
        "mode": "abs",
        "tail": _spacer_tail,
    }


def _no_horizontal_overflow(entry, sample, tolerances, width):
    viewport = sample.get("viewport") or {}
    return {
        "label": "无横向溢出",
        "invariant": "no-horizontal-overflow",
        "expected": _number(viewport, "width"),
        "actual": _number(viewport, "documentWidth"),
        # 容差也走清单（overflowPx）。写死 0 就等于清单说了不算，
        # 而「哪些宽度允许 1px 误差」是清单该管的事。
        "tolerance": _tolerance(tolerances, "overflowPx"),
        "mode": "max",
        "tail": _overflow_tail,
    }


def _bar_pinned(entry, sample, tolerances, width):
    # 页面内容比视口矮时根本滚不动，吸顶无从谈起：这是「不适用」，不是通过，
    # 也不能算失败——但必须在输出里留一行，否则人以为这条判定跑过。
    if sample.get("scrollable") is False:
        return {
            "label": "滚后吸顶",
            "invariant": "bar-pinned",
            "applicable": False,
            "reason": "吸顶 @%dpx：页面内容比视口矮（文档 %.0fpx / 视口 %.0fpx），无可滚动，不适用"
                      % (width, _number(sample, "scrollHeight") or 0.0,
                         _number(sample, "innerHeight") or 0.0),
        }
    return {
        "label": "滚后吸顶",
        "invariant": "bar-pinned",
        "expected": 0.0,
        "actual": _number(sample, "barTopAfterScroll"),
        "tolerance": _tolerance(tolerances, "offsetPx"),
        "mode": "abs",
        "tail": None,
    }


# 不变量名 → 从一条测量结果里取出期望/实测的函数。
CHECKS = {
    "bar-height": _bar_height,
    "spacer-gap": _spacer_gap,
    "no-horizontal-overflow": _no_horizontal_overflow,
    "bar-pinned": _bar_pinned,
}


def _assert_known(names):
    unknown = [name for name in names if name not in CHECKS]
    if unknown:
        raise UnknownInvariant("判定层没有实现这些判定：" + "、".join(unknown))


def _check(name, entry, sample, tolerances, width):
    """跑一条判定，返回 (失败条目 或 None, 人读行)。"""
    described = CHECKS[name](entry, sample, tolerances, width)
    if described.get("applicable") is False:
        return None, "  skip  " + described["reason"]
    label = described["label"]
    invariant = described["invariant"]
    expected = described["expected"]
    actual = described["actual"]
    tolerance = described["tolerance"]

    if actual is None or expected is None:
        missing = "清单声明了这个断点，但没有测到" if actual is None else "缺少期望值"
        failure = {
            "invariant": invariant,
            "width": width,
            "expected": expected,
            "actual": actual,
            "tolerance": tolerance,
            "message": "%s @%dpx：%s" % (label, width, missing),
        }
        return failure, "  FAIL " + failure["message"]

    diff = actual - expected
    # 闭区间：差值恰好等于容差算通过（容差是「最多差这么多」）。
    passed = abs(diff) <= tolerance if described["mode"] == "abs" else diff <= tolerance
    if passed:
        return None, "  ok   %s @%dpx：%.2fpx" % (label, width, actual)

    tail = described["tail"]
    if tail is None:
        line = "%s @%dpx：期望 %g，实测 %.2f（差 %+.1fpx，容差 ±%gpx）" \
            % (label, width, expected, actual, diff, tolerance)
    else:
        line = "%s @%dpx：%s，差 %+.1fpx（容差 ±%gpx）" \
            % (label, width, tail(expected, actual, diff, tolerance), diff, tolerance)
    failure = {
        "invariant": invariant,
        "width": width,
        "expected": expected,
        "actual": round(actual, 2),
        "tolerance": tolerance,
        "message": line,
    }
    return failure, "  FAIL " + line


def judge(spec, samples):
    """逐断点跑清单声明的全部不变量，返回 {"failures": [...], "lines": [...]}。

    纯函数：同样输入必得同样输出。
    """
    tolerances = spec.get("tolerance") or {}
    shared = spec.get("invariants") or ["bar-height"]
    _assert_known(shared)

    measured = {}
    for sample in samples or []:
        measured[int(sample["width"])] = sample

    failures = []
    lines = []
    for entry in spec.get("breaks") or []:
        width = int(entry["width"])
        sample = measured.get(width) or {}
        # 单个断点可以覆盖「这个宽度该查哪几条」（清单的 invariants 是默认值）。
        invariants = entry.get("invariants") or shared
        _assert_known(invariants)
        for name in invariants:
            failure, line = _check(name, entry, sample, tolerances, width)
            lines.append(line)
            if failure:
                failures.append(failure)

    return {"failures": failures, "lines": lines}


def judge_scan(spec, samples):
    """扫宽只查横向溢出：每个宽度都没有期望条高，逐个宽度只看这一条。"""
    names = (spec.get("scan") or {}).get("invariants") or ["no-horizontal-overflow"]
    if names != ["no-horizontal-overflow"]:
        raise UnknownInvariant("扫宽目前只支持 no-horizontal-overflow，清单里写的是："
                               + "、".join(names))

    tolerances = spec.get("tolerance") or {}
    failures = []
    lines = []
    for sample in samples or []:
        width = int(sample["width"])
        failure, line = _check("no-horizontal-overflow", {}, sample, tolerances, width)
        lines.append(line)
        if failure:
            failures.append(failure)

    return {"failures": failures, "lines": lines}

layout_probe_red_evidence_undefined()
