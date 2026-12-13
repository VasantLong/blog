#!/usr/bin/env bash
# measure-layout.test.sh — 布局探针的端到端契约测试。
#
# 三条契约，缺一条探针就不能当门禁：
#   1. 正确产物上必须绿（否则每天红灯，很快被忽略）
#   2. 期望值被改 2px 必须红，且输出点名断点与两个数字（否则改了高度也不知道红在哪）
#   3. 产物/页面不可达必须给出与断言失败不同的退出码（否则环境故障会被当成布局回归）
set -uo pipefail

ROOT=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)
PROBE="$ROOT/scripts/measure-layout.sh"
pass=0
fail=0
ok()  { printf '  ok   %s\n' "$1"; pass=$((pass + 1)); }
no()  { printf '  FAIL %s\n' "$1"; fail=$((fail + 1)); }

TMP=$(mktemp -d -t layout-test-XXXXXX)
trap 'rm -rf "$TMP"' EXIT

# 探针只读构建产物，所以测试自己构建一遍，不依赖别人留下的陈旧 public/。
if command -v hugo >/dev/null 2>&1; then
  ( cd "$ROOT" && hugo --minify --gc >"$TMP/build.log" 2>&1 ) || { echo "构建失败，见日志"; tail -5 "$TMP/build.log"; exit 1; }
else
  echo "  FAIL hugo 不在 PATH（探针需要构建产物；跳过等于什么都没验证）"
  exit 1
fi

# 0. 判定层自测：构造数据驱动，不起浏览器。端到端与它走同一份 logic，两次都要绿。
if python3 "$ROOT/scripts/tests/layout-verdict.test.py" >"$TMP/verdict.log" 2>&1; then
  ok "判定层构造数据自测通过"
else
  no "判定层构造数据自测失败"
  sed 's/^/       /' "$TMP/verdict.log"
fi

# 1. 绿：产物正确时退出码 0。
out=$("$PROBE" 2>&1); code=$?
if [ "$code" -eq 0 ]; then ok "正确产物上退出码 0"; else no "正确产物上退出码 $code（期望 0）"; printf '%s\n' "$out" | sed 's/^/       /'; fi

# 1b. --json 的 stdout 必须能被程序直接吃掉：纯 JSON，且量的是条体而非包装层。
out=$("$PROBE" --json 2>/dev/null); code=$?
if [ "$code" -eq 0 ] && printf '%s' "$out" | python3 -c 'import json,sys
d=json.load(sys.stdin)
assert d["breaks"], "no breaks"
assert all(b["measurements"]["bar"]["height"] > 0 for b in d["breaks"]), "bar not measured"' 2>/dev/null; then
  ok "--json 的 stdout 是纯 JSON，且量到条体高度"
else
  no "--json 的 stdout 不是纯 JSON，或缺 bar 量测"
fi

# 2. 红：把最后一个断点的期望条高改 2px，必须失败，且点名宽度与期望/实测。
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

# 3. 环境错误：产物目录不可达必须是 2，与断言失败（1）区分开。
out=$(LAYOUT_PUBLIC_DIR="$TMP/nowhere" "$PROBE" 2>&1); code=$?
if [ "$code" -eq 2 ]; then ok "产物缺失时退出码 2（环境错误）"; else no "产物缺失时退出码 $code（期望 2）"; printf '%s\n' "$out" | sed 's/^/       /'; fi

printf '\n%s 项通过，%s 项失败\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
