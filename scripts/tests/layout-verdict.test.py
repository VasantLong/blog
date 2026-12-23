#!/usr/bin/env python3
"""判定层构造数据自测：不起浏览器、不读产物，验证红绿与边界。"""
import importlib.util
import os
import sys

# 探针仓里不生成 __pycache__。
sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODULE_PATH = os.path.join(ROOT, "scripts", "layout_verdict.py")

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


def load_module():
    spec = importlib.util.spec_from_file_location("layout_verdict", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


try:
    verdict = load_module()
except Exception as exc:
    print("  FAIL 载入判定模块 %s：%s" % (MODULE_PATH, exc))
    print("\n0 项通过，1 项失败")
    sys.exit(1)


# 容差 0.5，让 0.4 / 0.6 落在边界两侧。
SPEC = {
    "tolerance": {"heightPx": 0.5, "offsetPx": 0.5},
    "invariants": ["bar-height"],
    "breaks": [{"width": 1024, "barHeight": 57}],
}

# 与真实清单容差一致（±1px）。
PROD_SPEC = {
    "tolerance": {"heightPx": 1, "offsetPx": 0.5},
    "invariants": ["bar-height"],
    "breaks": [{"width": 1024, "barHeight": 57}],
}

ALL_SPEC = {
    "tolerance": {"heightPx": 0.5, "offsetPx": 0.5, "overflowPx": 0},
    "invariants": ["bar-height", "spacer-gap", "no-horizontal-overflow", "bar-pinned"],
    "breaks": [{"width": 1024, "barHeight": 57}],
}

SCAN_SPEC = {
    "tolerance": {"heightPx": 1, "offsetPx": 0.5, "overflowPx": 0},
    "invariants": ["bar-height"],
    "scan": {"fromWidth": 320, "toWidth": 352, "step": 8},
    "breaks": [{"width": 1024, "barHeight": 57}],
}


def sample(width, bar_height, spacer_height=None, bar_top=0.0,
           document_width=None, bar_top_after_scroll=0.0,
           scrollable=True, scroll_height=2400.0, inner_height=800.0,
           main_top=None):
    """构造一条测量结果；main_top 默认贴在条底。"""
    if spacer_height is None:
        spacer_height = bar_height
    if document_width is None:
        document_width = width
    bar_bottom = bar_top + bar_height
    if main_top is None:
        main_top = bar_bottom
    return {
        "width": width,
        "bar": {"top": bar_top, "height": bar_height, "bottom": bar_bottom},
        "spacer": {"top": 0.0, "height": spacer_height,
                   "bottom": spacer_height},
        "main": {"top": main_top, "height": scroll_height,
                  "bottom": main_top + scroll_height},
        "viewport": {"width": width, "documentWidth": document_width},
        "barTopAfterScroll": bar_top_after_scroll,
        "scrollable": scrollable,
        "scrollHeight": scroll_height,
        "innerHeight": inner_height,
    }


result = verdict.judge(SPEC, [sample(1024, 57.0)])
if result["failures"]:
    no("等于期望时应当全绿", result["failures"])
else:
    ok("等于期望时全绿")

result = verdict.judge(SPEC, [sample(1024, 57.4)])
if result["failures"]:
    no("差 0.4px（容差 0.5）应当全绿", result["failures"])
else:
    ok("差 0.4px 仍绿（容差没写反）")

result = verdict.judge(SPEC, [sample(1024, 57.5)])
if result["failures"]:
    no("差恰好等于容差（0.5）应当全绿", result["failures"])
else:
    ok("差恰好等于容差仍绿（比较是闭区间）")

result = verdict.judge(SPEC, [sample(1024, 57.6)])
failures = result["failures"]
if len(failures) != 1:
    no("差 0.6px（容差 0.5）应当恰好一条失败", failures)
else:
    entry = failures[0]
    missing = [key for key in ("invariant", "width", "expected", "actual")
               if key not in entry]
    if missing:
        no("失败条目缺少字段 " + "/".join(missing), entry)
    elif (entry["invariant"], entry["width"], entry["expected"], entry["actual"]) \
            != ("bar-height", 1024, 57.0, 57.6):
        no("失败条目的不变量/宽度/期望/实测不对", entry)
    else:
        ok("差 0.6px 判红，条目含不变量/宽度/期望/实测")

green = verdict.judge(PROD_SPEC, [sample(1024, 57.9)])
red = verdict.judge(PROD_SPEC, [sample(1024, 58.1)])
if green["failures"]:
    no("容差 1px 时差 0.9px 应当全绿", green["failures"])
elif len(red["failures"]) != 1:
    no("容差 1px 时差 1.1px 应当判红", red["failures"])
else:
    ok("容差 ±1px 两侧分别绿/红")

result = verdict.judge(SPEC, [sample(1024, 65.0)])
if len(result["failures"]) == 1:
    ok("差 8px 判红")
else:
    no("差 8px 应当判红", result["failures"])

wide_spec = {
    "tolerance": {"heightPx": 0.5, "offsetPx": 0.5},
    "invariants": ["bar-height"],
    "breaks": [{"width": 360, "barHeight": 65}, {"width": 1280, "barHeight": 57}],
}
result = verdict.judge(wide_spec, [sample(360, 57.0), sample(1280, 65.0)])
widths = sorted(entry["width"] for entry in result["failures"])
if widths == [360, 1280]:
    ok("断点对调时两个宽度都判红")
else:
    no("断点对调时应判红 360 与 1280", result["failures"])

result = verdict.judge(wide_spec, [sample(360, 65.0)])
widths = [entry["width"] for entry in result["failures"]]
if widths != [1280]:
    no("漏测时应当只有 1280 判红（360 实测正确）", result["failures"])
else:
    ok("清单声明但没测到的断点判红，测到的那个不误伤")

unknown = dict(wide_spec, invariants=["bar-height", "no-such-invariant"])
try:
    verdict.judge(unknown, [sample(360, 65.0), sample(1280, 57.0)])
except verdict.UnknownInvariant:
    ok("不认识的判定被拒绝（不静默跳过）")
except Exception as exc:  # 别的异常说明判定层崩了，那也不能算这项通过
    no("不认识的判定应当抛 UnknownInvariant，实际抛了 " + type(exc).__name__, exc)
else:
    no("清单里的未知判定被静默忽略了")

no_tolerance = {"invariants": ["bar-height"], "breaks": [{"width": 1024, "barHeight": 57}]}
try:
    verdict.judge(no_tolerance, [sample(1024, 57.0)])
except verdict.UnknownInvariant:
    ok("清单缺 tolerance 时报错（不默默兜底）")
except Exception as exc:
    no("清单缺 tolerance 应当抛 UnknownInvariant，实际抛了 " + type(exc).__name__, exc)
else:
    no("清单缺 tolerance 时用了代码里的默认值")

no_expected = {"tolerance": {"heightPx": 1}, "invariants": ["bar-height"],
               "breaks": [{"width": 1024}]}
try:
    verdict.judge(no_expected, [sample(1024, 57.0)])
except verdict.UnknownInvariant:
    ok("清单条目缺 barHeight 时报错")
except Exception as exc:
    no("清单条目缺 barHeight 应当抛 UnknownInvariant，实际抛了 " + type(exc).__name__, exc)
else:
    no("清单条目缺 barHeight 时被当成通过")

result = verdict.judge(SPEC, [sample(1024, 65.0)])
line = "\n".join(result.get("lines") or [])
if "1024px" in line and "期望" in line and "实测" in line:
    ok("人读行点名宽度并给出期望/实测")
else:
    no("人读行缺少宽度或期望/实测", line)

# --- 另外三条不变量 ---

result = verdict.judge(dict(ALL_SPEC, invariants=["spacer-gap"]), [sample(1024, 57.0)])
if result["failures"]:
    no("正文顶边贴条底时应当全绿", result["failures"])
else:
    ok("正文顶边贴条底时全绿")

result = verdict.judge(dict(ALL_SPEC, invariants=["spacer-gap"]),
                       [sample(1024, 57.0, main_top=65.0)])
failures = result["failures"]
if len(failures) != 1:
    no("正文被推低 8px 应当恰好一条失败", failures)
elif "推低" not in failures[0]["message"] or "8" not in failures[0]["message"]:
    no("失败信息没说清是正文被推低 8px", failures[0]["message"])
else:
    ok("正文被推低 8px 判红，并说明方向")

result = verdict.judge(dict(ALL_SPEC, invariants=["spacer-gap"]),
                       [sample(1024, 57.0, main_top=49.0)])
failures = result["failures"]
if len(failures) != 1:
    no("正文被盖住 8px 应当恰好一条失败", failures)
elif "盖住" not in failures[0]["message"]:
    no("失败信息没说清是正文被条盖住", failures[0]["message"])
else:
    ok("正文被盖住 8px 判红，并说明方向")

result = verdict.judge(dict(ALL_SPEC, invariants=["spacer-gap"]),
                       [sample(1024, 57.0, spacer_height=73.0)])
if result["failures"]:
    no("正文没动时占位块撑高不该判红", result["failures"])
else:
    ok("占位块撑高但正文没动时仍绿（量的是正文顶边）")

result = verdict.judge(dict(ALL_SPEC, invariants=["no-horizontal-overflow"]),
                       [sample(1024, 57.0, document_width=1032.0)])
failures = result["failures"]
if len(failures) != 1 or "溢出" not in failures[0]["message"]:
    no("文档宽 1032 > 视口 1024 应当判横向溢出", failures)
else:
    ok("文档宽超出视口判横向溢出")

result = verdict.judge(dict(ALL_SPEC, invariants=["no-horizontal-overflow"]),
                       [sample(1024, 57.0, document_width=1024.0)])
if result["failures"]:
    no("文档宽等于视口宽应当全绿", result["failures"])
else:
    ok("文档宽等于视口宽全绿")

red = verdict.judge(dict(ALL_SPEC, invariants=["bar-pinned"]),
                    [sample(1024, 57.0, bar_top_after_scroll=12.0)])
green = verdict.judge(dict(ALL_SPEC, invariants=["bar-pinned"]),
                      [sample(1024, 57.0, bar_top_after_scroll=0.0)])
if len(red["failures"]) != 1:
    no("滚动后条顶边 12px 应当判红", red["failures"])
elif green["failures"]:
    no("滚动后条顶边 0px 应当全绿", green["failures"])
else:
    ok("滚动后条顶边不为 0 判红、为 0 判绿")

clean = verdict.judge(ALL_SPEC, [sample(1024, 57.0)])
if clean["failures"]:
    no("四条不变量在好样本上应当零失败", clean["failures"])
else:
    ok("四条不变量在好样本上零失败")

both = verdict.judge(ALL_SPEC, [sample(1024, 65.0, main_top=73.0)])
names = sorted(entry["invariant"] for entry in both["failures"])
if names == ["bar-height", "spacer-gap"]:
    ok("一条样本违反两条时两条都报")
else:
    no("同一断点违反两条时应报两条", both["failures"])

short = verdict.judge(dict(ALL_SPEC, invariants=["bar-pinned"]),
                      [sample(1024, 57.0, scrollable=False,
                              scroll_height=780.0, inner_height=800.0)])
line = "\n".join(short.get("lines") or [])
if short["failures"]:
    no("滚不动时吸顶不该判失败（是不适用）", short["failures"])
elif "skip" not in line or "1024px" not in line:
    no("滚不动时吸顶要留一行 skip 并点名断点", line)
else:
    ok("滚不动时吸顶记 skip（仍点名断点，不冒充通过）")

# --- 扫宽 ---

override = dict(ALL_SPEC, breaks=[{"width": 1024, "barHeight": 57,
                                   "invariants": ["bar-height"]}])
result = verdict.judge(override, [sample(1024, 57.0, main_top=65.0, document_width=1032.0)])
if result["failures"]:
    no("断点覆盖成只查条高时，其余不变量不该参与", result["failures"])
else:
    ok("断点可以用 invariants 覆盖全局清单")

loose = dict(ALL_SPEC, tolerance={"heightPx": 0.5, "offsetPx": 0.5, "overflowPx": 8},
             invariants=["no-horizontal-overflow"])
green = verdict.judge(loose, [sample(1024, 57.0, document_width=1032.0)])
red = verdict.judge(loose, [sample(1024, 57.0, document_width=1033.0)])
if green["failures"]:
    no("容差 8px 时超 8px 应当全绿", green["failures"])
elif len(red["failures"]) != 1:
    no("容差 8px 时超 9px 应当判红", red["failures"])
else:
    ok("横向溢出容差读清单（overflowPx 不写死）")

missing = dict(ALL_SPEC, tolerance={"heightPx": 0.5, "offsetPx": 0.5},
               invariants=["no-horizontal-overflow"])
try:
    verdict.judge(missing, [sample(1024, 57.0)])
except verdict.UnknownInvariant:
    ok("清单缺 overflowPx 时报错")
else:
    no("清单缺 overflowPx 时用了代码里的默认值")

scans = [{"width": w, "viewport": {"width": w, "documentWidth": w}} for w in (320, 328, 336)]
result = verdict.judge_scan(SCAN_SPEC, scans)
if result["failures"]:
    no("扫宽全干净时应当零失败", result["failures"])
else:
    ok("扫宽全干净时零失败")

scans = [{"width": 320, "viewport": {"width": 320, "documentWidth": 320}},
         {"width": 328, "viewport": {"width": 328, "documentWidth": 328}},
         {"width": 336, "viewport": {"width": 336, "documentWidth": 344}}]
result = verdict.judge_scan(SCAN_SPEC, scans)
failures = result["failures"]
if len(failures) != 1 or failures[0]["width"] != 336:
    no("扫宽应当只报 336px 那一条", failures)
elif "溢出" not in failures[0]["message"] or "344" not in failures[0]["message"]:
    no("扫宽失败信息要给出文档宽与视口宽", failures[0]["message"])
else:
    ok("扫宽只报溢出的那个宽度，并给出两个宽度值")

print("\n%d 项通过，%d 项失败" % (passed, failed))
sys.exit(0 if failed == 0 else 1)
