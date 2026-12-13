# layout-probe.py — 布局探针，由 scripts/measure-layout.sh 喂给 browser-harness 执行。
#
# browser-harness 在 exec 之前已经起好守护进程，并把 new_tab / js / cdp / wait_for_load
# 等 helper 注入全局，所以这里不 import 任何 browser_harness 模块。
#
# 职责边界：本文件只负责「测量」——从浏览器里取回事实。判定是纯函数，在
# scripts/layout_verdict.py 里（另有构造数据自测 scripts/tests/layout-verdict.test.py）。
# 浏览器生命周期、构建产物、断点清单的路径都由启动器 scripts/measure-layout.sh 交进来。
#
# 退出码：0 全绿 / 1 有断言失败 / 2 环境错误。
#
# ruff: noqa: F821
# 上面那行是给 lint 看的：new_tab / js / cdp / wait_for_load 由 browser-harness 注入全局，
# 本文件里看不到定义，静态检查必然报 undefined name。别为了讨好 lint 去加假的 import——
# browser_harness 在 exec 环境里不可 import，加了会在运行时炸。
import base64
import functools
import importlib.util
import json
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PREFIX = "布局探针："

# 载入判定模块会顺手写下 __pycache__，别让测量在仓里留脏东西。
sys.dont_write_bytecode = True

# browser-harness 的 helper 会往真 stdout 打进度行（如 new_tab: <id> <url>），
# --json 时下游要的是纯 JSON，所以把 stdout 整体改道 stderr，最后再单独吐 JSON。
as_json = os.environ.get("LAYOUT_JSON") == "1"
JSON_STREAM = sys.stdout
if as_json:
    sys.stdout = sys.stderr


def env_error(message):
    print(PREFIX + message, file=sys.stderr)
    sys.exit(2)


public_dir = os.path.realpath(os.environ.get("LAYOUT_PUBLIC_DIR") or ".")
list_path = os.environ.get("LAYOUT_LIST") or ""
screenshot_dir = os.environ.get("LAYOUT_SCREENSHOT_DIR") or ""

if not os.path.isfile(os.path.join(public_dir, "index.html")):
    env_error(public_dir + "/index.html 不存在，先跑 hugo 构建")

try:
    with open(list_path, encoding="utf-8") as handle:
        spec = json.load(handle)
except (OSError, ValueError) as exc:
    env_error("读不到断点清单 " + list_path + "：" + str(exc))

breaks = spec.get("breaks") or []
if not breaks:
    env_error("断点清单里没有 breaks")

verdict_path = os.environ.get("LAYOUT_VERDICT") or ""
if not os.path.isfile(verdict_path):
    env_error("找不到判定层模块（LAYOUT_VERDICT=%s）" % verdict_path)

_verdict_spec = importlib.util.spec_from_file_location("layout_verdict", verdict_path)
verdict = importlib.util.module_from_spec(_verdict_spec)
_verdict_spec.loader.exec_module(verdict)

targets = spec.get("targets") or {}
bar_selector = targets.get("bar")
spacer_selector = targets.get("spacer")
main_selector = targets.get("main")
if not bar_selector:
    env_error("断点清单缺少 targets.bar（要量哪个元素）")
if not main_selector:
    # 占位判定量的是「正文顶边 vs 条底」：没有正文容器就没法判，别静默降级。
    env_error("断点清单缺少 targets.main（正文容器）")

# 视口高由清单给：1024/1280 用 800 高时页面恰好一屏，滚不动，吸顶判定会整条跳过。
viewport_height = int(spec.get("viewportHeight") or 800)
if viewport_height <= 0:
    env_error("清单的 viewportHeight 不合法：%r" % (spec.get("viewportHeight"),))


class _Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


httpd = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Handler, directory=public_dir))
httpd.daemon_threads = True
threading.Thread(target=httpd.serve_forever, daemon=True).start()
base_url = "http://127.0.0.1:%d/" % httpd.server_address[1]

# 视口读数只有一份，断点量测与扫宽共用，免得两处各写一遍再慢慢漂移。
VIEWPORT_EXPR = "{width: window.innerWidth, documentWidth: document.documentElement.scrollWidth}"

MEASURE_JS = (
    "JSON.stringify((() => {"
    " const sel = JSON.parse(%s);"
    " const box = (node) => { if (!node) return null;"
    "   const r = node.getBoundingClientRect();"
    "   return {height: r.height, top: r.top, bottom: r.bottom}; };"
    " const bar = box(document.querySelector(sel.bar));"
    " if (!bar) return {error: 'no-bar'};"
    " return {bar: bar, spacer: box(sel.spacer ? document.querySelector(sel.spacer) : null),"
    "         main: box(document.querySelector(sel.main)),"
    "         viewport: " + VIEWPORT_EXPR + "};"
    "})())"
) % json.dumps(json.dumps({"bar": bar_selector, "spacer": spacer_selector,
                           "main": main_selector}))

# 页面带 scroll-behavior: smooth：默认的 scrollTo 会走动画，读回来还是 0；
# 而且这些 helper 对「返回 undefined 的表达式」会等不到响应（实测 30s 超时）。
# 所以滚动一律显式 instant，并且让表达式最后有个值。
SCROLL_BOTTOM_JS = (
    "document.scrollingElement.scrollTo({top: document.scrollingElement.scrollHeight,"
    " behavior: 'instant'}); 'ok'"
)
SCROLL_TOP_JS = "document.scrollingElement.scrollTo({top: 0, behavior: 'instant'}); 'ok'"

PINNED_JS = (
    "JSON.stringify((() => {"
    " const node = document.querySelector(%s);"
    " if (!node) return {error: 'no-bar'};"
    " const r = node.getBoundingClientRect();"
    " return {barTopAfterScroll: r.top, scrollY: window.scrollY,"
    "         scrollHeight: document.scrollingElement.scrollHeight,"
    "         innerHeight: window.innerHeight};"
    "})())"
) % json.dumps(bar_selector)

OVERFLOW_JS = "JSON.stringify({viewport: " + VIEWPORT_EXPR + "})"

SCAN_JS = SCROLL_TOP_JS


def measure(raw, width, what):
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        env_error("量测脚本没有返回 JSON（%s，宽度 %dpx）" % (what, width))


def set_width(width):
    cdp("Emulation.setDeviceMetricsOverride", width=width, height=viewport_height,
        deviceScaleFactor=1, mobile=False)


try:
    new_tab(base_url + spec.get("site", {}).get("path", "index.html"))
    wait_for_load()
except Exception as exc:
    env_error("浏览器打不开页面：" + type(exc).__name__ + ": " + str(exc))

records = []
for entry in breaks:
    width = int(entry["width"])
    set_width(width)
    js(SCROLL_TOP_JS)
    measured = measure(js(MEASURE_JS), width, "断点量测")
    if "error" in measured:
        env_error("页面上找不到 %s" % bar_selector)

    if screenshot_dir:
        try:
            shot = cdp("Page.captureScreenshot", format="png")
            payload = (shot or {}).get("data") or (shot or {}).get("result", {}).get("data")
            if not payload:
                env_error("截图没有返回数据（宽度 %dpx）" % width)
            os.makedirs(screenshot_dir, exist_ok=True)
            path = os.path.join(screenshot_dir, "index-%d.png" % width)
            with open(path, "wb") as handle:
                handle.write(base64.b64decode(payload))
            print(PREFIX + "截图 " + path, file=sys.stderr)
        except OSError as exc:
            env_error("截图写不下去：" + str(exc))

    # 吸顶：滚到页面底部再看条顶边，position:fixed 应当仍为 0。
    js(SCROLL_BOTTOM_JS)
    pinned = measure(js(PINNED_JS), width, "吸顶量测")
    if "error" in pinned:
        env_error("页面上找不到 %s（吸顶量测）" % bar_selector)
    scrollable = pinned["scrollHeight"] > pinned["innerHeight"]
    if scrollable and pinned["scrollY"] <= 0:
        env_error("页面没有真的滚动起来（宽度 %dpx），吸顶判定不可信" % width)

    records.append({
        "width": width,
        "expected": {key: value for key, value in entry.items() if key not in ("width", "note")},
        "measurements": measured,
        "barTopAfterScroll": pinned["barTopAfterScroll"],
        "scrollY": pinned["scrollY"],
        "scrollable": scrollable,
        "scrollHeight": pinned["scrollHeight"],
        "innerHeight": pinned["innerHeight"],
    })

scan_report = None
scan_spec = spec.get("scan") or {}
if scan_spec:
    from_width = int(scan_spec["fromWidth"])
    to_width = int(scan_spec["toWidth"])
    step = int(scan_spec.get("step") or 8)
    if step <= 0 or to_width < from_width:
        env_error("清单的 scan 区间不合法：%s" % json.dumps(scan_spec))
    scans = []
    for width in range(from_width, to_width + 1, step):
        set_width(width)
        js(SCAN_JS)
        scans.append({"width": width,
                      "viewport": measure(js(OVERFLOW_JS), width, "扫宽量测")["viewport"]})
    scan_report = {"fromWidth": from_width, "toWidth": to_width, "step": step,
                   "widths": len(scans), "scans": scans}

httpd.shutdown()

# 测量到此为止。下面是判定：纯函数在 scripts/layout_verdict.py，跟浏览器无关，
# 有构造数据自测（scripts/tests/layout-verdict.test.py）。
samples = [{
    "width": record["width"],
    "bar": record["measurements"]["bar"],
    "spacer": record["measurements"]["spacer"],
    "main": record["measurements"]["main"],
    "viewport": record["measurements"]["viewport"],
    "barTopAfterScroll": record["barTopAfterScroll"],
    "scrollable": record["scrollable"],
    "scrollHeight": record["scrollHeight"],
    "innerHeight": record["innerHeight"],
} for record in records]

try:
    judged = verdict.judge(spec, samples)
    scanned = verdict.judge_scan(spec, scan_report["scans"]) if scan_report else {"failures": [],
                                                                                  "lines": []}
except verdict.UnknownInvariant as exc:
    env_error(str(exc))

failures = judged["failures"] + scanned["failures"]
lines = judged["lines"] + scanned["lines"]

report = {
    "path": spec.get("site", {}).get("path", "index.html"),
    "targets": {"bar": bar_selector, "spacer": spacer_selector, "main": main_selector},
    "tolerance": spec.get("tolerance") or {},
    "invariants": spec.get("invariants") or [],
    "breaks": [{"width": r["width"], "expected": r["expected"],
                "measurements": r["measurements"],
                "barTopAfterScroll": r["barTopAfterScroll"],
                "scrollY": r["scrollY"],
                "scrollable": r["scrollable"]} for r in records],
    "scan": scan_report,
    "failures": failures,
}

print("%s%d 个断点%s，%d 条失败" % (PREFIX, len(records),
      ("、扫宽 %d 个宽度" % scan_report["widths"]) if scan_report else "", len(failures)))
for line in lines:
    print(line)
if as_json:
    print(json.dumps(report, ensure_ascii=False, indent=2), file=JSON_STREAM)

sys.exit(1 if failures else 0)
