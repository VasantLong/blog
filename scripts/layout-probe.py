# -*- coding: utf-8 -*-
# layout-probe.py — 在 browser-harness 的 exec 环境里运行（helpers 已预导入：new_tab / js / cdp / wait_for_load）。
# 只做两步：把各断点的几何量取回来，再对着断点清单判红判绿。
# 退出码：0 全绿 / 1 有断言失败 / 2 环境错误（浏览器、产物、清单读不到）。
import functools
import json
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PREFIX = "布局探针："


def env_error(message):
    print(PREFIX + message, file=sys.stderr)
    sys.exit(2)


public_dir = os.path.realpath(os.environ.get("LAYOUT_PUBLIC_DIR") or ".")
list_path = os.environ.get("LAYOUT_LIST") or ""
as_json = os.environ.get("LAYOUT_JSON") == "1"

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


class _Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


httpd = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Handler, directory=public_dir))
httpd.daemon_threads = True
threading.Thread(target=httpd.serve_forever, daemon=True).start()
base_url = "http://127.0.0.1:%d/" % httpd.server_address[1]

MEASURE_JS = (
    "JSON.stringify((() => {"
    " const h = document.querySelector('header');"
    " if (!h) return {error: 'no-header'};"
    " const r = h.getBoundingClientRect();"
    " const d = document.documentElement;"
    " return {headerHeight: r.height, headerTop: r.top,"
    "         viewportWidth: window.innerWidth, documentWidth: d.scrollWidth};"
    "})())"
)

try:
    new_tab(base_url + spec.get("site", {}).get("path", "index.html"))
    wait_for_load()
except Exception as exc:
    env_error("浏览器打不开页面：" + type(exc).__name__ + ": " + str(exc))

records = []
for entry in breaks:
    width = int(entry["width"])
    cdp("Emulation.setDeviceMetricsOverride", width=width, height=800,
        deviceScaleFactor=1, mobile=False)
    js("window.scrollTo(0, 0)")
    raw = js(MEASURE_JS)
    try:
        measured = json.loads(raw)
    except (TypeError, ValueError):
        env_error("量测脚本没有返回 JSON（宽度 %dpx）" % width)
    if "error" in measured:
        env_error("页面上找不到 <header>")
    records.append({
        "width": width,
        "expected": {key: value for key, value in entry.items() if key not in ("width", "note")},
        "measurements": measured,
    })

httpd.shutdown()

tolerance = float((spec.get("tolerance") or {}).get("heightPx", 1))
failures = []
lines = []
for record in records:
    width = record["width"]
    expected = float(record["expected"]["headerHeight"])
    actual = float(record["measurements"]["headerHeight"])
    diff = actual - expected
    if abs(diff) > tolerance:
        failures.append({
            "invariant": "header-height",
            "width": width,
            "expected": expected,
            "actual": round(actual, 2),
            "tolerance": tolerance,
            "message": "条高 @%dpx：期望 %g，实测 %.2f（差 %+.1fpx，容差 ±%gpx）"
                       % (width, expected, actual, diff, tolerance),
        })
        lines.append("  FAIL " + failures[-1]["message"])
    else:
        lines.append("  ok   条高 @%dpx：%.2fpx" % (width, actual))

report = {
    "url": base_url + spec.get("site", {}).get("path", "index.html"),
    "tolerance": {"heightPx": tolerance},
    "breaks": [{"width": r["width"], "expected": r["expected"],
                "measurements": {k: round(v, 2) if isinstance(v, float) else v
                                 for k, v in r["measurements"].items()}}
               for r in records],
    "failures": failures,
}

stream = sys.stderr if as_json else sys.stdout
print("%s%d 个断点，%d 条失败" % (PREFIX, len(records), len(failures)), file=stream)
for line in lines:
    print(line, file=stream)
if as_json:
    print(json.dumps(report, ensure_ascii=False, indent=2))

sys.exit(1 if failures else 0)
