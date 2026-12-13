#!/usr/bin/env python3
"""layout-verdict.test.py — 判定层的构造数据自测。

不起浏览器、不读产物、不碰环境变量：只把「清单 + 测量结果」喂给判定函数，
断言它红绿正确。这层存在的理由是容差写反、断点取错、比较对象搞混这类错误
在端到端跑一遍里看不出来（浏览器一绿就绿），而构造数据能直接问到边界。
"""
import importlib.util
import os
import sys

# 载入判定模块会生成 __pycache__；探针仓里不想要这些副产物。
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


# 判定模块缺失是仓内缺陷（不是环境问题），所以仍按断言失败退 1；
# 环境类错误由启动器与探针负责退 2。
try:
    verdict = load_module()
except Exception as exc:
    print("  FAIL 载入判定模块 %s：%s" % (MODULE_PATH, exc))
    print("\n0 项通过，1 项失败")
    sys.exit(1)


# 构造数据：容差取 0.5，好让 0.4 / 0.6 这一对卡在边界两侧。
SPEC = {
    "tolerance": {"heightPx": 0.5},
    "invariants": ["bar-height"],
    "breaks": [{"width": 1024, "barHeight": 57}],
}

# 与真实清单 test/layout-breaks.json 的容差一致（±1px）：生产值本身也要被问到。
PROD_SPEC = {
    "tolerance": {"heightPx": 1},
    "invariants": ["bar-height"],
    "breaks": [{"width": 1024, "barHeight": 57}],
}


def sample(width, bar_height):
    return {"width": width, "barHeight": bar_height, "barTop": 0.0,
            "spacerHeight": bar_height, "viewportWidth": width,
            "documentWidth": width}


# 1. 实测等于期望：绿。
result = verdict.judge(SPEC, [sample(1024, 57.0)])
if result["failures"]:
    no("等于期望时应当全绿", result["failures"])
else:
    ok("等于期望时全绿")

# 2. 差 0.4px（容差内）：绿。
result = verdict.judge(SPEC, [sample(1024, 57.4)])
if result["failures"]:
    no("差 0.4px（容差 0.5）应当全绿", result["failures"])
else:
    ok("差 0.4px 仍绿（容差没写反）")

# 3. 差恰好等于容差：绿（闭区间）。改成 < 会把浮点抖动判红。
result = verdict.judge(SPEC, [sample(1024, 57.5)])
if result["failures"]:
    no("差恰好等于容差（0.5）应当全绿", result["failures"])
else:
    ok("差恰好等于容差仍绿（比较是闭区间）")

# 4. 差 0.6px（容差外）：红，且点名不变量 / 宽度 / 期望 / 实测。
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

# 5. 真实容差 ±1px 的两侧：0.9 绿、1.1 红。防止清单容差被改宽或代码兜底成别的值。
green = verdict.judge(PROD_SPEC, [sample(1024, 57.9)])
red = verdict.judge(PROD_SPEC, [sample(1024, 58.1)])
if green["failures"]:
    no("容差 1px 时差 0.9px 应当全绿", green["failures"])
elif len(red["failures"]) != 1:
    no("容差 1px 时差 1.1px 应当判红", red["failures"])
else:
    ok("容差 ±1px 两侧分别绿/红")

# 6. 差 8px：红。
result = verdict.judge(SPEC, [sample(1024, 65.0)])
if len(result["failures"]) == 1:
    ok("差 8px 判红")
else:
    no("差 8px 应当判红", result["failures"])

# 7. 断点取错：清单说 360 是 65、1280 是 57，量测结果却对调了 —— 两条都要红。
wide_spec = {
    "tolerance": {"heightPx": 0.5},
    "invariants": ["bar-height"],
    "breaks": [{"width": 360, "barHeight": 65}, {"width": 1280, "barHeight": 57}],
}
result = verdict.judge(wide_spec, [sample(360, 57.0), sample(1280, 65.0)])
widths = sorted(entry["width"] for entry in result["failures"])
if widths == [360, 1280]:
    ok("断点对调时两个宽度都判红")
else:
    no("断点对调时应判红 360 与 1280", result["failures"])

# 8. 漏测：清单里有 1280，测量结果里没有 —— 不能悄悄当通过，且不能牵连 360。
result = verdict.judge(wide_spec, [sample(360, 65.0)])
widths = [entry["width"] for entry in result["failures"]]
if widths != [1280]:
    no("漏测时应当只有 1280 判红（360 实测正确）", result["failures"])
else:
    ok("清单声明但没测到的断点判红，测到的那个不误伤")

# 9. 清单声明了探针不认识的判定：必须抛错，不能静默忽略。
unknown = dict(wide_spec, invariants=["bar-height", "no-horizontal-overflow"])
try:
    verdict.judge(unknown, [sample(360, 65.0), sample(1280, 57.0)])
except verdict.UnknownInvariant:
    ok("不认识的判定被拒绝（不静默跳过）")
except Exception as exc:  # 别的异常说明判定层崩了，那也不能算这项通过
    no("不认识的判定应当抛 UnknownInvariant，实际抛了 " + type(exc).__name__, exc)
else:
    no("清单里的未知判定被静默忽略了")

# 10. 清单缺容差：不能靠代码里的默认值蒙混过去。
no_tolerance = {"invariants": ["bar-height"], "breaks": [{"width": 1024, "barHeight": 57}]}
try:
    verdict.judge(no_tolerance, [sample(1024, 57.0)])
except verdict.UnknownInvariant:
    ok("清单缺 tolerance 时报错（不默默兜底）")
except Exception as exc:
    no("清单缺 tolerance 应当抛 UnknownInvariant，实际抛了 " + type(exc).__name__, exc)
else:
    no("清单缺 tolerance 时用了代码里的默认值")

# 11. 清单条目缺期望值：同样报错，而不是甩 KeyError 裸栈。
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

# 12. 人读行里点名宽度与期望/实测（端到端失败信息靠这一段）。
result = verdict.judge(SPEC, [sample(1024, 65.0)])
line = "\n".join(result.get("lines") or [])
if "1024px" in line and "期望" in line and "实测" in line:
    ok("人读行点名宽度并给出期望/实测")
else:
    no("人读行缺少宽度或期望/实测", line)

print("\n%d 项通过，%d 项失败" % (passed, failed))
sys.exit(0 if failed == 0 else 1)
