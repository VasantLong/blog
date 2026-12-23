#!/usr/bin/env bash
# 布局探针端到端契约测试：绿、红、环境错误、报告结构、单条失败与截图出口。
set -uo pipefail

ROOT=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)
PROBE="$ROOT/scripts/measure-layout.sh"
pass=0
fail=0
ok()  { printf '  ok   %s\n' "$1"; pass=$((pass + 1)); }
no()  { printf '  FAIL %s\n' "$1"; fail=$((fail + 1)); }

TMP=$(mktemp -d -t layout-test-XXXXXX)
trap 'rm -rf "$TMP"' EXIT

# 一律用空闲端口冷启动，避免复用本机遗留的浏览器/daemon（会走 CI 没有的路径）。
BH_PORT=$(python3 -c 'import socket
s = socket.socket()
s.bind(("127.0.0.1", 0))
print(s.getsockname()[1])
s.close()')
export BH_PORT

# 测试自己构建，不依赖陈旧 public/。
if command -v hugo >/dev/null 2>&1; then
  ( cd "$ROOT" && hugo --minify --gc >"$TMP/build.log" 2>&1 ) || { echo "构建失败，见日志"; tail -5 "$TMP/build.log"; exit 1; }
else
  echo "  FAIL hugo 不在 PATH（探针需要构建产物；跳过等于什么都没验证）"
  exit 1
fi

if python3 "$ROOT/scripts/tests/layout-verdict.test.py" >"$TMP/verdict.log" 2>&1; then
  ok "判定层构造数据自测通过"
else
  no "判定层构造数据自测失败"
  sed 's/^/       /' "$TMP/verdict.log"
fi

out=$("$PROBE" 2>&1); code=$?
if [ "$code" -eq 0 ]; then ok "正确产物上退出码 0"; else no "正确产物上退出码 $code（期望 0）"; printf '%s\n' "$out" | sed 's/^/       /'; fi

out=$("$PROBE" --json 2>/dev/null); code=$?
if [ "$code" -eq 0 ] && printf '%s' "$out" | python3 -c 'import json,sys
d=json.load(sys.stdin)
assert d["breaks"], "no breaks"
assert all(b["measurements"]["bar"]["height"] > 0 for b in d["breaks"]), "bar not measured"' 2>/dev/null; then
  ok "--json 的 stdout 是纯 JSON，且量到条体高度"
else
  no "--json 的 stdout 不是纯 JSON，或缺 bar 量测"
fi

cat >"$TMP/check-report.py" <<'PY'
import json, sys

d = json.load(sys.stdin)
assert d["failures"] == [], "failures should be empty on a good build: %r" % d["failures"]
assert d["invariants"] == [
    "bar-height",
    "spacer-gap",
    "no-horizontal-overflow",
    "bar-pinned",
], d["invariants"]

for b in d["breaks"]:
    m = b["measurements"]
    for part in ("bar", "spacer", "main"):
        for key in ("height", "top", "bottom"):
            assert isinstance(m[part][key], (int, float)), (b["width"], part, key)
    assert isinstance(m["viewport"]["width"], (int, float)), b["width"]
    assert isinstance(m["viewport"]["documentWidth"], (int, float)), b["width"]
    assert isinstance(b["barTopAfterScroll"], (int, float)), b["width"]
    assert isinstance(b["scrollable"], bool), b["width"]
    assert b["scrollable"] is True, "%spx 滚不动，吸顶判定会跳过（检查 viewportHeight）" % b["width"]
    assert b["scrollY"] > 0, "%spx 没有真的滚动，吸顶结论不可信" % b["width"]

scan = d["scan"]
assert (scan["fromWidth"], scan["toWidth"], scan["step"]) == (320, 1600, 8), scan["step"]
expected_widths = (scan["toWidth"] - scan["fromWidth"]) // scan["step"] + 1
assert scan["widths"] == expected_widths == len(scan["scans"]), (scan["widths"], len(scan["scans"]))
assert scan["scans"][0]["width"] == 320 and scan["scans"][-1]["width"] == 1600
for s in scan["scans"]:
    assert isinstance(s["viewport"]["documentWidth"], (int, float)), s["width"]
PY
if printf '%s' "$out" | python3 "$TMP/check-report.py" 2>"$TMP/report.err"; then
  ok "报告带齐四条不变量实测值与扫宽（320→1600 步长 8）"
else
  no "报告结构不完整"
  sed 's/^/       /' "$TMP/report.err"
fi

start=$(date +%s)
"$PROBE" >/dev/null 2>&1
elapsed=$(( $(date +%s) - start ))
if [ "$elapsed" -lt 60 ]; then ok "单次运行 ${elapsed}s（上限 60s）"; else no "单次运行 ${elapsed}s，超过 60s 上限"; fi

cp -a "$ROOT/public" "$TMP/site"
python3 - "$TMP/site/index.html" <<'PY'
import sys

path = sys.argv[1]
html = open(path, encoding="utf-8").read()
style = "<style>header > .site-header-spacer{height:73px !important}</style>"
assert "</head>" in html
open(path, "w", encoding="utf-8").write(html.replace("</head>", style + "</head>", 1))
PY
out=$(LAYOUT_PUBLIC_DIR="$TMP/site" "$PROBE" 2>&1); code=$?
if [ "$code" -eq 1 ]; then ok "占位块撑高 8px 后退出码 1"; else no "占位块撑高 8px 后退出码 $code（期望 1）"; printf '%s\n' "$out" | sed 's/^/       /'; fi
fails=$(printf '%s\n' "$out" | grep -c 'FAIL')
if [ "$fails" -eq 4 ]; then ok "只有四条断点的占位判定变红（$fails 条）"; else no "失败条数 $fails（期望 4，其他不变量不该被牵连）"; printf '%s\n' "$out" | sed 's/^/       /'; fi
otherFails=$(printf '%s\n' "$out" | grep 'FAIL' | grep -v '正文顶边' || true)
if [ -n "$otherFails" ]; then
  no "除了占位判定还有别的判定变红"
  printf '%s\n' "$otherFails" | sed 's/^/       /'
else
  ok "变红的只有占位判定"
fi

mkdir -p "$TMP/shots"
LAYOUT_SCREENSHOT_DIR="$TMP/shots" "$PROBE" >/dev/null 2>&1
python3 - "$TMP/shots" "$ROOT/test/layout-breaks.json" <<'PY'
import json, os, struct, sys

shots, spec_path = sys.argv[1], sys.argv[2]
widths = [int(b["width"]) for b in json.load(open(spec_path, encoding="utf-8"))["breaks"]]
files = sorted(os.listdir(shots))
missing = [w for w in widths if "index-%d.png" % w not in files]
if missing:
    raise SystemExit("缺少截图：%r（实际 %r）" % (missing, files))
for w in widths:
    with open(os.path.join(shots, "index-%d.png" % w), "rb") as fh:
        head = fh.read(33)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("index-%d.png 不是 PNG" % w)
    actual = struct.unpack(">I", head[16:20])[0]
    if actual != w:
        raise SystemExit("index-%d.png 宽 %dpx，与断点不符" % (w, actual))
PY
if [ $? -eq 0 ]; then ok "截图出口每个断点一张 PNG，宽度与断点一致"; else no "截图出口不可用或尺寸不对"; fi

python3 - "$ROOT/test/layout-breaks.json" "$TMP/mutated.json" <<'PY'
import json, sys
src, dst = sys.argv[1], sys.argv[2]
spec = json.load(open(src, encoding="utf-8"))
spec["breaks"][-1]["barHeight"] += 2
json.dump(spec, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
width=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1],encoding="utf-8"))["breaks"][-1]["width"])' "$TMP/mutated.json")
out=$(LAYOUT_LIST="$TMP/mutated.json" "$PROBE" 2>&1); code=$?
if [ "$code" -eq 1 ]; then ok "期望值改 2px 后退出码 1"; else no "期望值改 2px 后退出码 $code（期望 1）"; printf '%s\n' "$out" | sed 's/^/       /'; fi
case "$out" in
  *"${width}px"*) ok "失败信息点名断点宽度 ${width}px" ;;
  *) no "失败信息没有点名断点宽度 ${width}px"; printf '%s\n' "$out" | sed 's/^/       /' ;;
esac
case "$out" in
  *期望*实测*) ok "失败信息同时给出期望与实测" ;;
  *) no "失败信息缺少期望/实测"; printf '%s\n' "$out" | sed 's/^/       /' ;;
esac

out=$(LAYOUT_PUBLIC_DIR="$TMP/nowhere" "$PROBE" 2>&1); code=$?
if [ "$code" -eq 2 ]; then ok "产物缺失时退出码 2（环境错误）"; else no "产物缺失时退出码 $code（期望 2）"; printf '%s\n' "$out" | sed 's/^/       /'; fi

cat >"$TMP/fake-cdp.py" <<'PY'
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

port = int(sys.argv[1])


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/json/version":
            body = json.dumps({"webSocketDebuggerUrl":
                               "ws://127.0.0.1:%d/devtools/browser/dead" % port}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
PY
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')
python3 "$TMP/fake-cdp.py" "$PORT" &
FAKE_PID=$!
trap 'kill "$FAKE_PID" 2>/dev/null; rm -rf "$TMP"' EXIT
for _ in $(seq 1 20); do
  body=$(curl -s --noproxy '*' -m 1 "http://127.0.0.1:$PORT/json/version")
  grep -q webSocketDebuggerUrl <<< "$body" && break
  sleep 0.2
done
out=$(BH_PORT="$PORT" timeout 120 "$PROBE" 2>&1); code=$?
if [ "$code" -eq 2 ]; then ok "调试端口被非浏览器占用时退出码 2（环境错误）"; else no "调试端口被占用时退出码 $code（期望 2，不能是断言失败 1）"; printf '%s\n' "$out" | tail -5 | sed 's/^/       /'; fi

printf '\n%s 项通过，%s 项失败\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
