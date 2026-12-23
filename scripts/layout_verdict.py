"""判定层：纯函数，把断点清单与测量结果变成失败列表。

spec 来自 test/layout-breaks.json；samples 每条含 width、bar/spacer/main/viewport、
barTopAfterScroll、scrollable 等字段（scrollable=False 时吸顶记 skip）。
清单格式错误抛 UnknownInvariant（探针按环境错误退 2）。
"""


class UnknownInvariant(ValueError):
    """清单要求了判定层做不了的事。"""


def _tolerance(tolerances, key):
    if key not in tolerances:
        raise UnknownInvariant("清单的 tolerance 缺少 " + key)
    return float(tolerances[key])


def _expected(entry, key, width):
    if key not in entry:
        raise UnknownInvariant("清单里 %spx 的断点没有 %s" % (width, key))
    return float(entry[key])


def _number(source, key):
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


# mode "abs"：|diff| <= tolerance；"max"：diff <= tolerance（只禁止偏大）。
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
        "tolerance": _tolerance(tolerances, "overflowPx"),
        "mode": "max",
        "tail": _overflow_tail,
    }


def _bar_pinned(entry, sample, tolerances, width):
    # 滚不动时记 skip（不适用），不算通过也不算失败。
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
    # 闭区间：差值恰好等于容差算通过。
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
    """逐断点跑清单声明的全部不变量。"""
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
        invariants = entry.get("invariants") or shared
        _assert_known(invariants)
        for name in invariants:
            failure, line = _check(name, entry, sample, tolerances, width)
            lines.append(line)
            if failure:
                failures.append(failure)

    return {"failures": failures, "lines": lines}


def judge_scan(spec, samples):
    """扫宽只查横向溢出。"""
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
