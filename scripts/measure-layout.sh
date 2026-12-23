#!/usr/bin/env bash
# 布局探针：量当前构建产物，判定固定顶栏的几何不变量。
# 用法：scripts/measure-layout.sh [--json] [--screenshot <dir>]
# 退出码：0 全绿 / 1 断言失败 / 2 环境错误（产物、清单、浏览器不可用）。
# public/index.html 缺失时自动构建；显式 LAYOUT_PUBLIC_DIR 时不代劳。
set -uo pipefail

ROOT=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
LIST=${LAYOUT_LIST:-$ROOT/test/layout-breaks.json}
PUBLIC=${LAYOUT_PUBLIC_DIR:-$ROOT/public}
PUBLIC_OVERRIDDEN=${LAYOUT_PUBLIC_DIR:+1}
CDP_PORT=${BH_PORT:-9222}
CDP_URL="http://127.0.0.1:${CDP_PORT}"
JSON_OUT=0
SCREENSHOT_DIR=${LAYOUT_SCREENSHOT_DIR:-}

while [ $# -gt 0 ]; do
  arg=$1
  shift
  case $arg in
    --json) JSON_OUT=1 ;;
    --screenshot)
      [ $# -gt 0 ] || { echo "布局探针：--screenshot 后面要给目录" >&2; exit 2; }
      SCREENSHOT_DIR=$1
      shift ;;
    -h|--help)
      awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"
      exit 0 ;;
    *) echo "布局探针：未知参数 $arg" >&2; exit 2 ;;
  esac
done

[ -f "$LIST" ] || { echo "布局探针：找不到断点清单 $LIST" >&2; exit 2; }

if [ ! -f "$PUBLIC/index.html" ] && [ -z "$PUBLIC_OVERRIDDEN" ]; then
  if ! command -v hugo >/dev/null 2>&1; then
    echo "布局探针：$PUBLIC/index.html 不存在，且 PATH 上没有 hugo" >&2
    exit 2
  fi
  echo "布局探针：产物缺失，先构建（hugo）" >&2
  if ! ( cd "$ROOT" && hugo --minify --gc --cleanDestinationDir --quiet ) >&2; then
    echo "布局探针：hugo 构建失败" >&2
    exit 2
  fi
  [ -f "$PUBLIC/index.html" ] || { echo "布局探针：构建后仍没有 $PUBLIC/index.html" >&2; exit 2; }
fi

probe_bin() {
  if [ -n "${BH_BIN:-}" ] && [ -x "${BH_BIN}" ]; then printf '%s\n' "$BH_BIN"; return 0; fi
  if command -v browser-harness >/dev/null 2>&1; then command -v browser-harness; return 0; fi
  if [ -x "$HOME/.local/bin/browser-harness" ]; then printf '%s\n' "$HOME/.local/bin/browser-harness"; return 0; fi
  printf '%s\n' "$HOME/.local/share/uv/tools/browser-harness/bin/browser-harness"
}

BH=$(probe_bin)
[ -x "$BH" ] || { echo "布局探针：找不到 browser-harness（可用 BH_BIN 指定）" >&2; exit 2; }

cdp_alive() {
  local body
  body=$(curl -s --noproxy '*' -m 2 "$CDP_URL/json/version" 2>/dev/null)
  grep -q '"webSocketDebuggerUrl"' <<< "$body"
}

CHROME_PID=""
PROFILE=""
KEEP_LOG=""
LOG=$(mktemp -t layout-probe-chrome-XXXXXX.log)
cleanup() {
  if [ -n "$CHROME_PID" ] && kill -0 "$CHROME_PID" 2>/dev/null; then
    kill "$CHROME_PID" 2>/dev/null
    wait "$CHROME_PID" 2>/dev/null
  fi
  [ -n "$PROFILE" ] && rm -rf "$PROFILE"
  # 启动失败时保留日志作现场证据。
  [ -z "$KEEP_LOG" ] && rm -f "$LOG"
}
trap cleanup EXIT

if ! cdp_alive; then
  CHROME_BIN=${BH_CHROME_BIN:-}
  if [ -z "$CHROME_BIN" ]; then
    for candidate in \
      "$HOME/.local/share/chrome-for-testing/chrome-linux64/chrome" \
      "$(command -v google-chrome 2>/dev/null || true)" \
      "$(command -v google-chrome-stable 2>/dev/null || true)" \
      "$(command -v chromium 2>/dev/null || true)"; do
      if [ -n "$candidate" ] && [ -x "$candidate" ]; then CHROME_BIN=$candidate; break; fi
    done
  fi
  if [ -z "$CHROME_BIN" ] || [ ! -x "$CHROME_BIN" ]; then
    echo "布局探针：没有可用的 Chrome（装上 google-chrome，或用 BH_CHROME_BIN 指定路径）" >&2
    exit 2
  fi
  PROFILE=$(mktemp -d -t layout-probe-profile-XXXXXX)
  "$CHROME_BIN" \
    --headless=new \
    --remote-debugging-port="$CDP_PORT" \
    --remote-allow-origins='*' \
    --user-data-dir="$PROFILE" \
    --no-first-run --no-default-browser-check --no-sandbox \
    --disable-backgrounding-occluded-windows \
    --disable-renderer-backgrounding \
    --disable-background-timer-throttling \
    >"$LOG" 2>&1 &
  CHROME_PID=$!
  for _ in $(seq 1 40); do
    cdp_alive && break
    sleep 0.5
  done
  if ! cdp_alive; then
    KEEP_LOG=1
    echo "布局探针：浏览器没能在 $CDP_URL 起来（日志：$LOG）" >&2
    tail -5 "$LOG" >&2 || true
    exit 2
  fi
fi

OUT=$(mktemp -t layout-probe-out-XXXXXX)
ERR=$(mktemp -t layout-probe-err-XXXXXX)
# 只给 BU_CDP_URL；加 BH_REQUIRE_EXISTING_DAEMON 会在 CI 冷启动误报（2026-12-13）。
# BU_NAME 带 $$ 避免复用本机遗留的同名 daemon（绑着已死浏览器）。
LAYOUT_LIST="$LIST" \
LAYOUT_PUBLIC_DIR="$PUBLIC" \
LAYOUT_JSON="$JSON_OUT" \
LAYOUT_VERDICT="$ROOT/scripts/layout_verdict.py" \
LAYOUT_SCREENSHOT_DIR="$SCREENSHOT_DIR" \
BU_CDP_URL="$CDP_URL" \
BU_NAME="layout-probe-$$" \
BH_TELEMETRY=0 \
no_proxy="${no_proxy:-localhost,127.0.0.1,::1}" \
NO_PROXY="${NO_PROXY:-localhost,127.0.0.1,::1}" \
  "$BH" <"$ROOT/scripts/layout-probe.py" >"$OUT" 2>"$ERR"
code=$?
cat "$ERR" >&2
cat "$OUT"

if [ "$code" -ne 0 ] && [ "$code" -ne 1 ] && [ "$code" -ne 2 ]; then
  echo "布局探针：浏览器不可用（browser-harness 退出码 $code）" >&2
  rm -f "$OUT" "$ERR"
  exit 2
fi
if [ "$code" -eq 1 ] && ! grep -q '布局探针：' "$OUT" "$ERR"; then
  echo "布局探针：browser-harness 未输出探针报告（环境问题）" >&2
  rm -f "$OUT" "$ERR"
  exit 2
fi
rm -f "$OUT" "$ERR"
exit "$code"
