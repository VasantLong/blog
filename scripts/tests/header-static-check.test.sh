#!/usr/bin/env bash
# 固定顶栏静态断言的构造产物测试：改坏产物/清单断言红，同步改数断言绿。
set -uo pipefail

ROOT=$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)
CHECK="$ROOT/scripts/header-static-check.py"
SPEC="$ROOT/test/layout-breaks.json"
pass=0
fail=0
ok()  { printf '  ok   %s\n' "$1"; pass=$((pass + 1)); }
no()  { printf '  FAIL %s\n' "$1"; fail=$((fail + 1)); }

TMP=$(mktemp -d -t header-static-test-XXXXXX)
trap 'rm -rf "$TMP"' EXIT

if command -v hugo >/dev/null 2>&1; then
  ( cd "$ROOT" && hugo --minify --gc >"$TMP/build.log" 2>&1 ) || { echo "构建失败"; tail -5 "$TMP/build.log"; exit 1; }
else
  echo "  FAIL hugo 不在 PATH（断言只读产物，没有产物就什么都没验证）"
  exit 1
fi

# 从清单推出两档条高与分界宽度。
read -r narrow wide split < <(python3 - "$SPEC" <<'PY'
import json, sys

spec = json.load(open(sys.argv[1], encoding="utf-8"))
breaks = spec["breaks"]
narrow = breaks[0]["barHeight"]
split = next(int(b["width"]) for b in breaks if b["barHeight"] != narrow)
wide = next(b["barHeight"] for b in breaks if int(b["width"]) == split)
print(narrow, wide, split)
PY
)

# 替换片段不存在即报错，防止测试假绿。
cat >"$TMP/rewrite.py" <<'PY'
import sys

src, dst, old, new = sys.argv[1:5]
html = open(src, encoding="utf-8").read()
if old not in html:
    raise SystemExit("要替换的片段不在产物里: %r" % old)
open(dst, "w", encoding="utf-8").write(html.replace(old, new, 1))
PY
rewrite() { python3 "$TMP/rewrite.py" "$1" "$2" "$3" "$4"; }

ARTIFACT="$ROOT/public"

for check in spacer skip-link; do
  out=$(python3 "$CHECK" --check "$check" --artifact-dir "$ARTIFACT" --spec "$SPEC" 2>&1); code=$?
  if [ "$code" -ne 0 ]; then
    no "真实产物上 $check 检查应当通过"; printf '%s\n' "$out" | sed 's/^/       /'
  elif ! grep -q "${narrow}px" <<< "$out"; then
    no "$check 的成功信息没有引用清单里的 ${narrow}px（期望值可能不是从清单来的）"; printf '%s\n' "$out" | sed 's/^/       /'
  else
    ok "真实产物上 $check 通过，且信息引用清单的 ${narrow}px"
  fi
done

mkdir -p "$TMP/no-rule"
cp -a "$ROOT/public/index.html" "$TMP/no-rule/index.html"
rewrite "$ARTIFACT/index.html" "$TMP/no-rule/index.html" \
  "header>.site-header-spacer{min-height:${narrow}px}" ""
out=$(python3 "$CHECK" --check spacer --artifact-dir "$TMP/no-rule" --spec "$SPEC" 2>&1); code=$?
if [ "$code" -eq 1 ] && grep -q "${narrow}px" <<< "$out"; then
  ok "删掉窄屏占位规则后静态断言红，并点名 ${narrow}px"
else
  no "删掉窄屏占位规则后应当红并点名 ${narrow}px（退出码 $code）"; printf '%s\n' "$out" | sed 's/^/       /'
fi

mkdir -p "$TMP/drift"
cp -a "$ARTIFACT/index.html" "$TMP/drift/index.html"
python3 - "$SPEC" "$TMP/drift/spec.json" "$split" <<'PY'
import json, sys

src, dst, split = sys.argv[1], sys.argv[2], int(sys.argv[3])
spec = json.load(open(src, encoding="utf-8"))
for entry in spec["breaks"]:
    if int(entry["width"]) < split:
        entry["barHeight"] -= 1
json.dump(spec, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
driftNarrow=$((narrow - 1))
out=$(python3 "$CHECK" --check spacer --artifact-dir "$TMP/drift" --spec "$TMP/drift/spec.json" 2>&1); code=$?
if [ "$code" -eq 1 ] && grep -q "${driftNarrow}px" <<< "$out"; then
  ok "只改清单时静态断言红（点名 ${driftNarrow}px，说明读的是清单而非字面量）"
else
  no "只改清单时应当红并点名 ${driftNarrow}px（退出码 $code）"; printf '%s\n' "$out" | sed 's/^/       /'
fi

mkdir -p "$TMP/renumber"
driftWide=$((wide - 1))
rewrite "$ARTIFACT/index.html" "$TMP/renumber/a.html" \
  "min-height:${narrow}px" "min-height:${driftNarrow}px"
rewrite "$TMP/renumber/a.html" "$TMP/renumber/b.html" \
  "min-height:${wide}px" "min-height:${driftWide}px"
rewrite "$TMP/renumber/b.html" "$TMP/renumber/c.html" \
  "scroll-margin-top:${narrow}px" "scroll-margin-top:${driftNarrow}px"
rewrite "$TMP/renumber/c.html" "$TMP/renumber/index.html" \
  "scroll-margin-top:${wide}px" "scroll-margin-top:${driftWide}px"
python3 - "$SPEC" "$TMP/renumber/spec.json" <<'PY'
import json, sys

src, dst = sys.argv[1], sys.argv[2]
spec = json.load(open(src, encoding="utf-8"))
for entry in spec["breaks"]:
    entry["barHeight"] -= 1
json.dump(spec, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
for check in spacer skip-link; do
  out=$(python3 "$CHECK" --check "$check" --artifact-dir "$TMP/renumber" --spec "$TMP/renumber/spec.json" 2>&1); code=$?
  if [ "$code" -eq 0 ]; then
    ok "样式与清单同步改成 ${driftNarrow}/${driftWide}px 后 $check 仍绿（值来自清单）"
  else
    no "同步改数后 $check 仍应绿（说明脚本里藏了字面量）"; printf '%s\n' "$out" | sed 's/^/       /'
  fi
done

mkdir -p "$TMP/link"
rewrite "$ARTIFACT/index.html" "$TMP/link/index.html" \
  "scroll-margin-top:${wide}px" "scroll-margin-top:-125px"
out=$(python3 "$CHECK" --check skip-link --artifact-dir "$TMP/link" --spec "$SPEC" 2>&1); code=$?
if [ "$code" -eq 1 ]; then ok "宽屏落点被改坏后跳过链接检查红"; else no "宽屏落点被改坏后应当红（退出码 $code）"; fi

python3 - "$SPEC" "$TMP/no-note.json" <<'PY'
import json, sys

src, dst = sys.argv[1], sys.argv[2]
spec = json.load(open(src, encoding="utf-8"))
del spec["breaks"][0]["note"]
json.dump(spec, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
out=$(python3 "$CHECK" --check spacer --artifact-dir "$ARTIFACT" --spec "$TMP/no-note.json" 2>&1); code=$?
if [ "$code" -eq 1 ] && grep -q "note" <<< "$out"; then
  ok "清单条目缺 note 时被拒绝"
else
  no "清单条目缺 note 时应当拒绝（退出码 $code）"; printf '%s\n' "$out" | sed 's/^/       /'
fi

printf '\n%s 项通过，%s 项失败\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
