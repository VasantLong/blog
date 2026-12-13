#!/usr/bin/env bash
# header-static-check.test.sh — 固定顶栏静态断言的构造产物测试。
#
# 不起浏览器：拿真实产物复制一份、改坏其中一处 CSS，断言静态断言红；再改回
# 清单里的数（清单也一起改），断言它绿——后者证明像素值真的来自清单而不是脚本里的字面量。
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

# 清单里的三个数：两档条高与前缀断点宽度。测试用例按它们改名，脚本里不写死。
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

# 改一处片段写出一份新产物；片段不存在就报错（防止替换静默落空、测试假绿）。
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

# 1. 绿：真实产物上两条检查都通过，成功信息里带清单推出的数（不是脚本自带字面量）。
for check in spacer skip-link; do
  out=$(python3 "$CHECK" --check "$check" --artifact-dir "$ARTIFACT" --spec "$SPEC" 2>&1); code=$?
  if [ "$code" -ne 0 ]; then
    no "真实产物上 $check 检查应当通过"; printf '%s\n' "$out" | sed 's/^/       /'
  elif ! printf '%s' "$out" | grep -q "${narrow}px"; then
    no "$check 的成功信息没有引用清单里的 ${narrow}px（期望值可能不是从清单来的）"; printf '%s\n' "$out" | sed 's/^/       /'
  else
    ok "真实产物上 $check 通过，且信息引用清单的 ${narrow}px"
  fi
done

# 2. 负向 1：删掉窄屏档占位规则 —— 静态断言红（浏览器探针不参与，证明这条防线自己站得住）。
mkdir -p "$TMP/no-rule"
cp -a "$ROOT/public/index.html" "$TMP/no-rule/index.html"
rewrite "$ARTIFACT/index.html" "$TMP/no-rule/index.html" \
  "header>.site-header-spacer{min-height:${narrow}px}" ""
out=$(python3 "$CHECK" --check spacer --artifact-dir "$TMP/no-rule" --spec "$SPEC" 2>&1); code=$?
if [ "$code" -eq 1 ] && printf '%s' "$out" | grep -q "${narrow}px"; then
  ok "删掉窄屏占位规则后静态断言红，并点名 ${narrow}px"
else
  no "删掉窄屏占位规则后应当红并点名 ${narrow}px（退出码 $code）"; printf '%s\n' "$out" | sed 's/^/       /'
fi

# 3. 负向 2：只改清单（样式没动）—— 静态断言红，点名清单里的新数。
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
if [ "$code" -eq 1 ] && printf '%s' "$out" | grep -q "${driftNarrow}px"; then
  ok "只改清单时静态断言红（点名 ${driftNarrow}px，说明读的是清单而非字面量）"
else
  no "只改清单时应当红并点名 ${driftNarrow}px（退出码 $code）"; printf '%s\n' "$out" | sed 's/^/       /'
fi

# 4. 样式与清单同步改成别的数：必须绿 —— 若脚本里藏了字面量，这一项会红。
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

# 5. 负向 3：宽屏档正文落点被改回主题的负偏移 —— 跳过链接检查红。
mkdir -p "$TMP/link"
rewrite "$ARTIFACT/index.html" "$TMP/link/index.html" \
  "scroll-margin-top:${wide}px" "scroll-margin-top:-125px"
out=$(python3 "$CHECK" --check skip-link --artifact-dir "$TMP/link" --spec "$SPEC" 2>&1); code=$?
if [ "$code" -eq 1 ]; then ok "宽屏落点被改坏后跳过链接检查红"; else no "宽屏落点被改坏后应当红（退出码 $code）"; fi

# 6. 负向 4：清单条目缺理由 —— 静态断言拒绝（清单要能自己解释每个数字）。
python3 - "$SPEC" "$TMP/no-note.json" <<'PY'
import json, sys

src, dst = sys.argv[1], sys.argv[2]
spec = json.load(open(src, encoding="utf-8"))
del spec["breaks"][0]["note"]
json.dump(spec, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
out=$(python3 "$CHECK" --check spacer --artifact-dir "$ARTIFACT" --spec "$TMP/no-note.json" 2>&1); code=$?
if [ "$code" -eq 1 ] && printf '%s' "$out" | grep -q "note"; then
  ok "清单条目缺 note 时被拒绝"
else
  no "清单条目缺 note 时应当拒绝（退出码 $code）"; printf '%s\n' "$out" | sed 's/^/       /'
fi

printf '\n%s 项通过，%s 项失败\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
